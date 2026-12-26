"""Generated-only sensitivity, feasibility and independent conservation tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_queue_stress.model import parse_plan, transform
from quantai.paper_queue_stress.replay import load_inputs, receipt_bytes, study, verify_receipt
from quantai.quote_stream.model import sha

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="1ac628568ff6c63b6c5aae31b66f08c4e7f362668c51a6a9d886ace030f3aeb0"
FIXTURE="497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd"
BASE="cb3e08e7dc0807507489bb6daec9caef8ac1cd062b28a257137df76830b59bbf"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_queue_stress_plan.json",PLAN,FIX/"paper_microstructure.json",FIXTURE,BASE)


@pytest.fixture(scope="module")
def cases(inputs):
    r=study(*inputs)
    assert r["case_count"]==9 and not r["selection_or_calibration_performed"]
    return {v["case"]["case_id"]:v for v in r["scenarios"]}


def test_base_exact_known_ledger(cases):
    f=cases["BASE"]["full"]
    assert f["native"]["filled_lots"]==10 and f["native"]["cash_cents"]==4703
    assert f["fee_overlay"]["fee_aware_ledger"]["cash_cents"]==4703
    assert f["independent_fill_audit"]["independent_fifo_queue_reconciled"]


def test_half_capacity_exact_floor_and_no_clock_rewrite(inputs,cases):
    plan,data=inputs[:2]
    altered,summary=transform(data,plan["cases"][1])
    for old,new in zip(data["events"],altered["events"],strict=True):
        assert old["at_ms"]==new["at_ms"]
        if old["kind"]=="quote":
            assert new["bid_capacity_lots"]==old["bid_capacity_lots"]//2
            assert new["ask_capacity_lots"]==old["ask_capacity_lots"]//2
            assert new["market_ms"]==old["market_ms"] and new["bid_cents"]==old["bid_cents"]
    assert summary["floor_fraction_denominator"]==2
    assert cases["HALF-CAP"]["full"]["native"]["filled_lots"]==6


def test_no_capacity_no_fills(cases):
    f=cases["NO-CAP"]["full"]
    assert f["native"]["filled_lots"]==0 and f["native"]["cash_cents"]==5000
    assert f["native"]["queue_proxy_consumed_lots"]==0
    assert f["fee_overlay"]["mechanical_fee_total_cents"]==0


def test_fixed_queue_ack_cancel_latency_sensitivity(cases):
    assert cases["QUEUE-PLUS"]["full"]["native"]["filled_lots"]==6
    assert cases["ACK-DELAY"]["full"]["native"]["filled_lots"]==1
    assert cases["CANCEL-DELAY"]["full"]["native"]["filled_lots"]==12
    assert cases["COMBINED"]["full"]["native"]["filled_lots"]==0


def test_low_fee_same_native_trace_exact_side_split(cases):
    b,f=(cases[k]["full"] for k in ("BASE","FEE-LOW"))
    assert b["native"]==f["native"]
    overlay=f["fee_overlay"]
    assert overlay["mechanical_fee_total_cents"]==20
    assert (overlay["buy_fees_cents"],overlay["sell_fees_cents"])==(14,6)
    assert overlay["fee_aware_ledger"]["cash_cents"]==4683
    assert sum(r["fee_cents"] for r in overlay["instrument_aggregate"])==20


def test_fee_infeasible_not_alternative_portfolio(cases):
    b,f=(cases[k]["full"] for k in ("BASE","FEE-INFEASIBLE"))
    assert b["native"]==f["native"]
    a=f["fee_overlay"]
    assert not a["fee_aware_feasible_on_same_trace"] and a["fee_aware_ledger"] is None
    assert a["mechanical_cash_if_same_fills_cents"]==-1297
    assert a["mechanical_fee_total_cents"]==6000
    assert set(a["violation_counts"])=={"insufficient_fee_adjusted_buy_reserve","negative_fee_adjusted_cash","sell_fee_exceeds_principal"}


def test_every_scenario_prefix_and_exact_suffix_identity(cases):
    for c in cases.values():
        assert c["native_and_fee_prefix_equal"]
        d=c["observed_suffix_delta"]
        assert d["mechanical_cash_change_cents"]==-d["buy_principal_cents"]+d["sell_principal_cents"]-d["mechanical_fee_cents"]
        assert c["full"]["independent_fill_audit"]["causal_symbol_and_capacity_reconciled"]


def test_invalid_plan_duplicate_or_non_stress_rejected(inputs):
    plan=copy.deepcopy(inputs[0])
    plan["cases"][1]["case_id"]="BASE"
    with pytest.raises(ValueError):
        parse_plan(plan)
    plan=copy.deepcopy(inputs[0])
    plan["cases"][1]["capacity_numerator"]=3
    with pytest.raises(ValueError):
        parse_plan(plan)
    case=copy.deepcopy(inputs[0]["cases"][1])
    case["max_quote_age_ms"]=999
    with pytest.raises(ValueError):
        transform(inputs[1],case)


def test_source_pin_tamper_and_baseline_immutable(inputs):
    before=sha(inputs[1])
    study(*inputs)
    assert sha(inputs[1])==before
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    data=copy.deepcopy(inputs[1])
    data["initial_cash_cents"]+=1
    with pytest.raises(ValueError):
        study(inputs[0],data,*inputs[2:])


def test_repeat_receipt_no_raw_orders(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs) and b'"order_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["case_count"]==9
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_queue_stress.py"),"run",
         "--plan",str(FIX/"paper_queue_stress_plan.json"),"--expected-plan-sha256",PLAN,
         "--fixture",str(FIX/"paper_microstructure.json"),"--expected-fixture-sha256",FIXTURE,
         "--expected-base-receipt-sha256",BASE,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
