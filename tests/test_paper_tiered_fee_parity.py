"""Native unit/lot parity, non-linear fee and adverse clock evidence checks."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_tiered_fee_parity.model import project
from quantai.paper_tiered_fee_parity.replay import load_inputs, receipt_bytes, verify
from quantai.paper_tiered_fee_parity.review import charge, native_witness, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_tiered_fee_parity.json",P)


def variant(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def test_native_lots_and_source_units_exact(inputs):
    f,by,intents,trace,summary=native_witness(inputs[0])
    assert by["ALPHA"]["lot_units"]==5 and by["BETA"]["lot_units"]==10
    assert f.instruments[0].tick_cents_per_lot==10
    assert f.instruments[1].tick_cents_per_lot==10
    assert intents["buy-a"]["units"]==15
    assert summary["requested_lots"]==9 and summary["filled_lots"]==8
    assert summary["principal_buy_cents"]==2500 and summary["principal_sell_cents"]==1560
    assert summary["ending_cash_cents"]==49060
    assert trace[-1]["holdings"]=={"ALPHA":1,"BETA":1}


def test_adverse_stale_quote_has_no_fill(inputs):
    _,_,_,trace,summary=native_witness(inputs[0])
    r=next(x for x in trace if x["at"].endswith("13Z"))
    assert r["result"]["result"]=="stale_quote" and not r["result"]["fills"]
    assert r["active"]["buy-a"]==1
    assert summary["stale_quotes"]==1


def test_hand_cumulative_fee_and_prefix_reserve(inputs):
    zero,tier,extreme=study(*inputs)["fee_scenarios"]
    assert zero["total_cumulative_order_fee_cents"]==0 and zero["mechanical_same_fill_cash_cents"]==49060
    assert tier["total_cumulative_order_fee_cents"]==29
    assert tier["peak_buy_reserve_cents"]==2569
    assert tier["mechanical_same_fill_cash_cents"]==49031
    assert tier["fee_aware_ledger"]=={"cash_cents":49031,"holdings_source_units":{"ALPHA":5,"BETA":10}}
    assert [r["incremental_fee_cents"] for r in tier["incremental_fill_fee_trace"]]==[7,8,0,2,1,4,3,4]
    assert not extreme["fee_aware_same_fill_feasible"] and extreme["fee_aware_ledger"] is None
    assert extreme["total_cumulative_order_fee_cents"]==140000
    assert extreme["mechanical_same_fill_cash_cents"]==-90940


def test_partial_fee_partition_invariance():
    rule={"min_order_cents":7,"rate_bps":50}
    g=[0,500,1000,1500]
    increments=[charge(b,rule)-charge(a,rule) for a,b in zip(g,g[1:],strict=False)]
    assert increments==[7,0,1] and sum(increments)==charge(1500,rule)==8
    assert charge(0,rule)==0
    assert sum(charge(500,rule) for _ in range(3))==21


def test_fee_side_attribution_and_no_fill(inputs):
    tier=study(*inputs)["fee_scenarios"][1]
    a,b=tier["by_symbol_side"]
    assert (a["buy_units"],a["sell_units"],b["buy_units"],b["sell_units"])==(15,10,20,10)
    assert (a["buy_fee_cents"],a["sell_fee_cents"],b["buy_fee_cents"],b["sell_fee_cents"])==(8,8,10,3)
    assert tier["filled_order_count"]==4
    assert tier["fees_on_unfilled_orders_cents"]==0


def test_fractional_lot_and_off_tick_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"][2]["units"]=14
    with pytest.raises(ValueError,match="fractional lot"):
        project(d)
    d=deepcopy(inputs[0])
    d["events"][0]["bid_unit_cents"]=97
    with pytest.raises(ValueError,match="off source"):
        project(d)


def test_fractional_display_size_and_wrong_source_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["ask_units"]=49
    with pytest.raises(ValueError,match="fractional lot"):
        project(d)
    d=deepcopy(inputs[0])
    d["events"][0]["source"]="generated-beta"
    with pytest.raises(ValueError,match="wrong generated quote source"):
        project(d)


def test_future_market_clock_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["event_at"]="2026-01-05T09:00:02Z"
    with pytest.raises(ValueError,match="future"):
        project(d)


def test_zero_capacity_cannot_fill(inputs):
    d=deepcopy(inputs[0])
    d["events"][4]["ask_units"]=0
    r=variant(d)
    assert r["native_summary"]["filled_lots"]<8
    assert r["fee_scenarios"][0]["exact_native_prefix_conservation"]


def test_fee_policy_types_and_duplicate_scenario_refused(inputs):
    d=deepcopy(inputs[0])
    d["fee_scenarios"][0]["fee_by_symbol_side"]["ALPHA"]["buy"]["rate_bps"]=True
    with pytest.raises(ValueError,match="rate bps"):
        project(d)
    d=deepcopy(inputs[0])
    d["fee_scenarios"][1]["id"]="zero"
    with pytest.raises(ValueError,match="duplicate"):
        project(d)


def test_wrong_pin_and_nonlive_scope(inputs):
    with pytest.raises(ValueError,match="source fixture"):
        study(inputs[0],"0"*64)
    r=study(*inputs)
    assert r["actual_order_authorized"] is False
    assert r["recomputed_fee_aware_matching"] is False
    assert r["actual_execution_or_liquidity_inferred"] is False


def test_exact_receipt_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(f,expected,*inputs)["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"49031",b"49032"))
    with pytest.raises(ValueError,match="exact replay"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
