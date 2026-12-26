"""Preregistered generated acceptance review, exact alignment and withholding."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_cross_venue_exposure.review import study as exposure_study
from quantai.paper_operational_acceptance.evaluate import evaluate_case, study
from quantai.paper_operational_acceptance.model import REQUIRED, parse_plan
from quantai.paper_operational_acceptance.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.paper_status_reconciliation.replay import study as status_study

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="3f6f8bdb43673b09d5d2873f5b80178238d6ec3668de8453518a6c405dfc7b19"
STATUS_SOURCE="ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91"
EXPOSURE_PLAN="f65bce2c2971b4ce5fc9ae56ec19350a7d1a7d4013aa993f8344bab2ec8fde33"
STATUS="0a80a9c41831e1fd7e474202a61e29b23c3d9182acab4331e347695a99047923"
EXPOSURE="e0e4114a7896cd16510a67b27887cae30217eacbbeafe0aa6dcb536a196b014a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_operational_acceptance_plan.json",PLAN,FIX/"paper_status_reconciliation.json",
                       STATUS_SOURCE,FIX/"paper_cross_venue_exposure_plan.json",EXPOSURE_PLAN,STATUS,EXPOSURE)


@pytest.fixture(scope="module")
def receipt(inputs):
    return study(*inputs)


@pytest.fixture(scope="module")
def cases(receipt):
    return {c["case_id"]:c for c in receipt["cases"]}


def _criteria(case):
    return {c["criterion"]:c for c in case["criteria"]}


def test_all_mandatory_criteria_and_no_aggregate_safety_score(receipt):
    assert receipt["case_count"]==6 and not receipt["pooled_safety_score_computed"]
    assert not receipt["actual_execution_authorized"]
    for c in receipt["cases"]:
        assert tuple(v["criterion"] for v in c["criteria"])==REQUIRED
        assert c["preregistered_status_expectation_matches"] and c["preregistered_exposure_expectation_matches"]
        assert c["review_disposition"]=="withhold_known_block"
        assert not c["actual_execution_authorized"]
        assert all(v["required_review_evidence"] is None if v["state"]=="pass" else
                   bool(v["required_review_evidence"]) for v in c["criteria"])


def test_gap_known_hold_and_conditional_unknown(cases):
    c=cases["GAP"]
    r=_criteria(c)
    assert r["source_status_fresh"]["state"]=="hold"
    assert r["confirmed_terminal_residual"]["state"]=="hold"
    assert r["logical_intent_unique"]["state"]=="unknown"
    assert r["currency_obligation_limits"]["state"]=="hold"
    assert r["independent_ledger_evidence"]["state"]=="pass"


def test_status_recovered_not_exposure_clear(cases):
    c=cases["RECOVERED"]
    assert c["status_review"]=="eligible_for_manual_review_only"
    assert c["exposure_review"]=="hold_unknown_or_limit_condition"
    assert c["hold_criteria"]==["currency_gross_limits"]
    assert c["unknown_criteria"]==["independent_ledger_evidence"]
    assert not c["exact_status_summary_available"] and c["exact_exposure_assessment_available"]


@pytest.mark.parametrize("case",["COLLISION","STALE","CONFLICT-NEW"])
def test_missing_exact_exposure_never_carry_forward(cases,case):
    c=cases[case]
    assert not c["exact_exposure_assessment_available"]
    assert c["exposure_assessment_sha256"] is None
    assert _criteria(c)["currency_gross_limits"]["state"]=="unknown"
    assert _criteria(c)["no_execution_authority"]["state"]=="unknown"


def test_prior_terminal_conflict_mark_unknown_and_limit_unknown(cases):
    r=_criteria(cases["CONFLICT-PRIOR"])
    assert r["source_status_fresh"]["state"]=="hold"
    assert r["comparable_mark_coverage"]["state"]=="hold"
    assert r["currency_gross_limits"]["state"]=="unknown"
    assert r["currency_obligation_limits"]["state"]=="unknown"
    assert r["logical_intent_unique"]["state"]=="hold"


def test_preregistration_cannot_weaken_required_criteria(inputs):
    p=copy.deepcopy(inputs[0])
    p["required_criteria"].pop()
    with pytest.raises(ValueError,match="weakened"):
        parse_plan(p)
    p=copy.deepcopy(inputs[0])
    p["cases"][1]["mode"]=p["cases"][0]["mode"]
    with pytest.raises(ValueError):
        parse_plan(p)


def test_upstream_pin_or_content_tamper_refused(inputs):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    p=copy.deepcopy(inputs[2])
    p["mark_max_age_seconds"]+=1
    with pytest.raises(ValueError):
        study(inputs[0],inputs[1],p,*inputs[3:])


def test_expected_scenario_deviation_explicitly_withheld(inputs):
    p=copy.deepcopy(inputs[0])
    p["cases"][0]["expected_exposure_review"]="eligible_for_manual_exposure_review_only"
    c=study(p,*inputs[1:])["cases"][0]
    assert not c["preregistered_exposure_expectation_matches"]
    assert c["review_disposition"]=="withhold_scenario_contract_deviation"


def test_manual_eligibility_logic_never_authorizes_execution(inputs):
    # Unit-level decision logic oracle only; deliberately changed in-memory
    # aggregate fields are not verified upstream receipts or fixture evidence.
    plan,status_data,exposure_data,source_pin,_,status_pin,_=inputs
    s=status_study(status_data)
    e=exposure_study(exposure_data,status_data,source_pin,status_pin)
    s=copy.deepcopy(s)
    e=copy.deepcopy(e)
    s["prefix"]["wire_rows"]=14
    a=next(r for r in e["assessments"] if r["wire_sequence"]==14)
    for c in a["currency_gross_buckets"]:
        c["gross_limit_status"]["status"]="within_declared_bound"
    a["review_status"]="eligible_for_manual_exposure_review_only"
    case=copy.deepcopy(plan["cases"][1])
    case["expected_exposure_review"]=a["review_status"]
    r=evaluate_case(case,s,e)
    assert r["review_disposition"]=="eligible_for_manual_evidence_review_only"
    assert not r["actual_execution_authorized"] and r["manual_review_is_not_authorization"]


def test_exact_receipt_no_raw_ids(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b'"order_id"' not in raw and b'"intent_id"' not in raw and b'"event_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["case_count"]==6
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_operational_acceptance.py"),"run",
         "--plan",str(FIX/"paper_operational_acceptance_plan.json"),"--expected-plan-sha256",PLAN,
         "--fixture",str(FIX/"paper_status_reconciliation.json"),"--expected-fixture-sha256",STATUS_SOURCE,
         "--exposure-plan",str(FIX/"paper_cross_venue_exposure_plan.json"),"--expected-exposure-plan-sha256",EXPOSURE_PLAN,
         "--expected-status-receipt-sha256",STATUS,"--expected-exposure-receipt-sha256",EXPOSURE,"--out",str(p)]
    r=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert r.returncode==1 and p.read_bytes()==b"retain"
