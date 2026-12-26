"""Generated exposure bounds and separate currency/venue accounting tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_cross_venue_exposure.model import parse_plan
from quantai.paper_cross_venue_exposure.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.paper_cross_venue_exposure.review import limit, study

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="f65bce2c2971b4ce5fc9ae56ec19350a7d1a7d4013aa993f8344bab2ec8fde33"
SOURCE="ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91"
STATUS="0a80a9c41831e1fd7e474202a61e29b23c3d9182acab4331e347695a99047923"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_cross_venue_exposure_plan.json",PLAN,FIX/"paper_status_reconciliation.json",SOURCE,STATUS)


@pytest.fixture(scope="module")
def assessments(inputs):
    return study(*inputs)["assessments"]


def _venue(a,name):
    return next(v for v in a["venues"] if v["venue"]==name)


def _currency(a,name):
    return next(v for v in a["currency_gross_buckets"] if v["currency"]==name)


def test_gap_conditional_authorization_envelope_not_current_inventory(assessments):
    a=assessments[0]
    v=_venue(a,"generated-primary")
    b=v["symbol_bounds"][0]
    assert b["current_held_lots"] is None and b["historical_prefix_held_lots"]==1
    assert b["basis"]=="conditional_closed_generated_authorization_envelope"
    assert (b["guaranteed_lower_lots_within_stated_model"],b["possible_upper_lots_within_stated_model"])==(1,6)
    assert v["buy_obligation"]["upper_minor"]==510
    assert v["isolated_cash_covers_possible_buy_obligation"] is None
    assert a["review_status"]=="hold_unknown_or_limit_condition"


def test_currency_bucket_sum_no_fx_or_net(assessments):
    a=assessments[0]
    u,j=_currency(a,"USD"),_currency(a,"JPY")
    assert (u["minor_digits"],j["minor_digits"])==(2,0)
    assert (u["gross"]["lower_minor"],u["gross"]["upper_minor"])==(200,700)
    assert u["buy_obligation"]["upper_minor"]==510
    assert u["gross_limit_status"]["status"]==u["reservation_limit_status"]["status"]=="possible_upper_bound_exceeds_declared_limit"
    assert j["gross"]["upper_minor"]==4750
    assert not a["cross_currency_netting_or_fx_performed"]


def test_recovered_usd_exact_and_yen_pending_open_bounds(assessments):
    a=assessments[1]
    u,j=_currency(a,"USD"),_currency(a,"JPY")
    assert (u["gross"]["lower_minor"],u["gross"]["upper_minor"])==(300,300)
    assert u["buy_obligation"]["upper_minor"]==0
    v=_venue(a,"generated-yen")
    b=v["symbol_bounds"][0]
    assert (b["current_held_lots"],b["guaranteed_lower_lots_within_stated_model"],b["possible_upper_lots_within_stated_model"])==(1,0,5)
    assert b["historical_accepted_buy_obligation_upper_minor"]==2020
    assert b["known_pending_buy_obligation_upper_minor"]==2020
    assert j["buy_obligation"]["upper_minor"]==4040
    assert j["gross"]["upper_minor"]==4800 and j["gross_limit_status"]["status"]=="possible_upper_bound_exceeds_declared_limit"


def test_contradiction_unknown_not_optimistic_prefix(assessments):
    a=assessments[2]
    p=_venue(a,"generated-primary")["symbol_bounds"][0]
    assert p["historical_prefix_held_lots"]==2 and p["current_held_lots"] is None
    assert p["possible_upper_lots_within_stated_model"] is None
    u=_currency(a,"USD")["gross"]
    assert u["lower_minor"] is None and u["upper_minor"] is None
    assert u["known_lower_contribution_minor"]==100
    assert a["cross_venue_duplicate_logical_intent_count"]==1


def test_stale_mark_keeps_lots_but_not_valuation(assessments):
    v=_venue(assessments[2],"generated-yen")
    b=v["symbol_bounds"][0]
    assert b["current_held_lots"]==1 and b["possible_upper_lots_within_stated_model"]==5
    assert not b["fresh_generated_mark_available"] and b["gross_upper_minor"] is None
    assert v["buy_obligation"]["upper_minor"]==4040


def test_lower_definite_limit_and_unknown_separate():
    assert limit({"lower_minor":100,"upper_minor":200,"known_lower_contribution_minor":100},99)["status"]=="lower_bound_exceeds_declared_limit"
    assert limit({"lower_minor":None,"upper_minor":None,"known_lower_contribution_minor":100},99)["status"]=="lower_bound_exceeds_declared_limit"
    assert limit({"lower_minor":None,"upper_minor":None,"known_lower_contribution_minor":10},99)["status"]=="unknown_incomplete_exposure"


def test_even_all_local_limits_pass_never_authorized(inputs):
    plan=copy.deepcopy(inputs[0])
    next(c for c in plan["currencies"] if c["currency"]=="JPY")["gross_limit_minor"]=5000
    a=study(plan,*inputs[1:])["assessments"][1]
    assert all(a["conditions"].values()) and a["review_status"]=="eligible_for_manual_exposure_review_only"
    assert not a["actual_execution_authorized"]


def test_local_expected_ledger_and_currency_metadata_fail_closed(inputs):
    p=copy.deepcopy(inputs[0])
    p["local_ledgers"][0]["expected_full_ledger"]["cash_minor"]+=1
    with pytest.raises(ValueError,match="expected ledger"):
        study(p,*inputs[1:])
    p=copy.deepcopy(inputs[0])
    next(c for c in p["currencies"] if c["currency"]=="JPY")["minor_digits"]=2
    with pytest.raises(ValueError):
        parse_plan(p)


def test_envelope_violations_not_ignored(inputs):
    p=copy.deepcopy(inputs[0])
    p["venue_policies"][0]["symbol_limits"][0]["authorized_buy_lots"]=1
    with pytest.raises(ValueError,match="envelope"):
        study(p,*inputs[1:])


def test_future_mark_and_omitted_wire_rejected(inputs):
    p=copy.deepcopy(inputs[0])
    p["marks"][0]["market_at"]="2026-01-01T09:00:08Z"
    with pytest.raises(ValueError,match="future"):
        parse_plan(p)
    p=copy.deepcopy(inputs[0])
    p["assessments"][0]["as_of"]="2026-01-01T09:00:09Z"
    with pytest.raises(ValueError,match="omits"):
        study(p,*inputs[1:])


def test_future_mark_change_does_not_rewrite_earlier_assessments(inputs,assessments):
    p=copy.deepcopy(inputs[0])
    p["marks"][-1]["minor_per_lot"]+=1
    r=study(p,*inputs[1:])
    assert r["assessments"][:2]==assessments[:2]


def test_exact_source_pin_and_receipt(inputs,tmp_path):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs) and b'"order_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["assessment_count"]==3
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_cross_venue_exposure.py"),"run",
         "--plan",str(FIX/"paper_cross_venue_exposure_plan.json"),"--expected-plan-sha256",PLAN,
         "--fixture",str(FIX/"paper_status_reconciliation.json"),"--expected-fixture-sha256",SOURCE,
         "--expected-status-receipt-sha256",STATUS,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
