"""Hand oracles and independent generated source/receipt proofs."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.replay import load_inputs
from quantai.multi_paper_stress.study import prefix_pair
from quantai.multi_paper_tca.core import attribute, fill_cost
from quantai.multi_paper_tca.replay import receipt_bytes, verify_receipt
from quantai.multi_paper_tca.study import run_tca
from quantai.quote_stream.model import clock

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="641a3927fe2c516662ddf0d7758603b2e981ddec8f68cbfd818f9237ade84048"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"multi_paper_stress_plan.json",PLAN,FIX/"multi_paper_signals.json",SIGNALS,
                       FIX/"multi_paper_quotes.json",QUOTES)


@pytest.fixture(scope="module")
def grid(inputs):
    return run_tca(*inputs)


def test_buy_half_cent_oracle():
    r=fill_cost("buy",3,199,201,205,104,2)
    assert r["decision_to_arrival_half_cents"]==6
    assert r["arrival_to_execution_mid_half_cents"]==12
    assert r["spread_half_cents"]==9
    assert r["fee_half_cents"]==4
    assert r["executed_shortfall_half_cents"]==31


def test_sell_favorable_move_oracle():
    r=fill_cost("sell",2,200,204,210,104,1)
    assert r["decision_to_arrival_half_cents"]==-8
    assert r["arrival_to_execution_mid_half_cents"]==-12
    assert r["spread_half_cents"]==4
    assert r["executed_shortfall_half_cents"]==-14


@pytest.mark.parametrize("args",[("long",1,100,100,100,50,0),("buy",True,100,100,100,50,0),
                                  ("sell",1,100,100,100,60,0),("buy",1,100,100,100,50,-1)])
def test_invalid_fill_math(args):
    with pytest.raises((ValueError,ArithmeticError)):
        fill_cost(*args)


def test_base_reconciles_source_and_fee(grid):
    base=grid["cases"][0]
    a=base["full"]["totals"]
    assert base["paper_full_receipt_sha256"]=="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"
    assert grid["upstream_stress_receipt_sha256"]=="c83118eed4eb97ff032f2d1a7c1d596fd04576a965be8233d4aca7f7f9147886"
    assert (a["accepted_lots"],a["executed_lots"],a["native_rejected_lots"])==(11,9,8)
    assert (a["spread_half_cents"],a["arrival_to_execution_mid_half_cents"],a["fee_half_cents"])==(65,-10,36)
    assert a["executed_shortfall_half_cents"]==91
    assert a["arrival_to_fill_market_lot_seconds"]==45
    assert a["residual_unmarked_lots"]==2 and a["complete_implementation_shortfall_half_cents"] is None
    assert {r["stream_id"] for r in base["full"]["instrument_side"]}=={"alpha-iex","beta-sip"}


def test_same_fills_higher_fee_exact_increase(grid):
    base,higher=(v["full"]["totals"] for v in grid["cases"][:2])
    assert higher["executed_lots"]==base["executed_lots"]==9
    assert higher["executed_shortfall_half_cents"]-base["executed_shortfall_half_cents"]==144


def test_zero_fills_not_zero_total_cost(grid):
    combined=grid["cases"][-1]["full"]["totals"]
    assert combined["executed_shortfall_half_cents"]==0
    assert combined["residual_unmarked_lots"]==6
    assert combined["complete_implementation_shortfall_half_cents"] is None


def test_marked_residual_sale_is_favorable(inputs):
    _,s,q,_,_=inputs
    a,b=prefix_pair(s,q,clock("2026-01-01T09:00:14Z")[0])
    result,_=attribute(a,b,schedule(a,b))
    assert result["totals"]["residual_marked_lots"]==3
    assert result["totals"]["residual_known_opportunity_half_cents"]==-5
    assert result["totals"]["complete_implementation_shortfall_half_cents"]==77


def test_all_case_prefix_attribution_preserved(grid):
    assert grid["case_count"]==8 and not grid["selection_performed"]
    for case in grid["cases"]:
        assert case["executed_attribution_prefix_equal"]
        assert case["cutoff_residual_revalued_not_additive"]
        assert case["prefix"]["fill_attribution_count"]+case["observed_suffix_fill_count"]==case["full"]["fill_attribution_count"]


def test_tamper_fill_and_missing_evidence(inputs):
    _,s,q,_,_=inputs
    w=schedule(s,q)
    trace=copy.deepcopy(w.paper_trace)
    next(row for row in trace if row["result"]["fills"])["result"]["fills"][0]["price_cents"]+=1
    with pytest.raises(ArithmeticError):
        attribute(s,q,replace(w,paper_trace=trace))
    trace=tuple(row for row in w.paper_trace if not
                (row["event"]["kind"]=="quote" and row["event"]["observed_at"]=="2026-01-01T09:00:00Z"))
    with pytest.raises(ArithmeticError):
        attribute(s,q,replace(w,paper_trace=trace))


def test_exact_receipt_and_tamper(tmp_path,inputs):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b'"order_id"' not in raw and b'"signal_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    digest=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(p,digest,*inputs)["case_count"]==8
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain existing")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_multi_paper_tca.py"),"run",
         "--plan",str(FIX/"multi_paper_stress_plan.json"),"--expected-plan-sha256",PLAN,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain existing"


def test_nonzero_issue_delay_counts_without_price_rewrite(inputs):
    _,s,q,_,_=inputs
    first=replace(s.signals[0],issued_at="2026-01-01T09:00:01Z")
    changed=replace(s,signals=(first,*s.signals[1:]))
    result,_=attribute(changed,q,schedule(changed,q))
    assert result["totals"]["issue_to_arrival_lot_seconds"]==4
    assert result["totals"]["arrival_to_fill_market_lot_seconds"]==45
    assert result["totals"]["decision_to_arrival_half_cents"]==0


def test_nonzero_market_to_observed_latency_from_declared_variant(inputs):
    from quantai.multi_paper_stress.transform import _rebind
    _,s,q,_,_=inputs
    envelopes=tuple(replace(e,payload_json=e.payload_json.replace("09:00:07Z","09:00:06Z"))
                    if e.stream_id=="beta-sip" and e.arrival_at=="2026-01-01T09:00:07Z" else e
                    for e in q.envelopes)
    changed=replace(q,envelopes=envelopes)
    rebound=_rebind(s,changed)
    result,_=attribute(rebound,changed,schedule(rebound,changed))
    assert result["totals"]["market_to_observed_lot_seconds"]==1
    assert result["totals"]["arrival_to_fill_market_lot_seconds"]==44
    assert result["totals"]["executed_shortfall_half_cents"]==91
