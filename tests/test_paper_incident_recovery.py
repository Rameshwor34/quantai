"""Generated-only cross-witness incident recovery tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_incident_recovery.model import parse_plan
from quantai.paper_incident_recovery.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.paper_incident_recovery.review import REQUIRED, evaluate, study

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="ad18c8e46da5f862f44ec2e1b90d761fa25b526fc1e7d512b2a1dbb3095926fa"
TRANSPORT="b24c49e6f3b73dfc65656434ad3d8bd8aee0ba2e9a5d828d8d0e38a73dc1de2a"
RISK="74b97457d84a893bec51a780cce6c3eacc77febdf786bd94e1116a2e55153b7b"
EXPORT="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_incident_recovery_plan.json",PLAN,FIX/"paper_transport_sandbox_plan.json",TRANSPORT,
                       FIX/"paper_risk_plan.json",RISK,FIX/"paper_neutral_export.json",EXPORT,
                       FIX/"multi_paper_signals.json",SIGNALS,FIX/"multi_paper_quotes.json",QUOTES,PAPER)


@pytest.fixture(scope="module")
def cases(inputs):
    r=study(*inputs)
    assert r["case_count"]==4 and not r["baseline_mutated"]
    return {v["incident_id"]:v for v in r["incidents"]}


def test_all_conditions_true_is_manual_review_only():
    result=evaluate({k:True for k in REQUIRED})
    assert result["status"]=="eligible_for_manual_review_only"
    assert not result["new_submission_authorized"] and not result["actual_action_performed"]
    for k in REQUIRED:
        values={v:v!=k for v in REQUIRED}
        result=evaluate(values)
        assert result["status"]=="hold_freeze_new_simulated_submissions" and result["unmet_conditions"]==[k]


def test_missing_or_coerced_condition_rejected():
    with pytest.raises(ValueError):
        evaluate({k:True for k in REQUIRED[1:]})
    with pytest.raises(ValueError):
        evaluate({k:1 for k in REQUIRED})


def test_cancel_timeout_resolves_without_authorization(cases):
    c=cases["TIMEOUT"]
    assert c["detection"]["ambiguous_intent_count"]==1
    assert c["detection"]["last_wire_outcome"]=="timeout_ambiguous_no_state_inference"
    assert c["detection"]["risk_sample_at_assessment"] is False
    assert c["interim_incident_specific"]["all_incident_specific_conditions_met"]
    assert c["final"]["ambiguous_intent_count"]==0
    assert not c["final"]["new_submission_authorized"]


def test_missing_mark_remains_unresolved(cases):
    c=cases["MARK"]
    assert c["detection"]["risk_missing_held_mark_count"]==2
    assert c["detection"]["risk_sample_at_assessment"] is True
    assert not c["final_incident_specific"]["all_incident_specific_conditions_met"]
    assert c["final"]["risk_missing_held_mark_count"]==2


def test_observed_reservation_not_asserted_trapped(cases):
    c=cases["RESERVATION"]
    assert c["detection"]["native_reserved_sell_lots"]==3
    assert c["detection"]["known_open_accepted_residual_lots"]==3
    assert c["detection"]["ambiguous_intent_count"]==1
    assert c["final"]["native_reserved_sell_lots"]==0
    assert c["final_incident_specific"]["all_incident_specific_conditions_met"]


def test_delayed_source_recovers_exact_without_fiction(cases):
    c=cases["DELAY"]
    assert c["detection"]["last_wire_outcome"]=="out_of_order_source_refused_recovery_required"
    assert c["detection"]["source_known_rows"]==20
    assert not c["detection"]["conditions"]["ledger_reconciles_at_point"]
    assert c["interim"]["source_known_rows"]==22
    assert c["interim"]["conditions"]["ledger_reconciles_at_point"]
    assert not c["interim_incident_specific"]["all_incident_specific_conditions_met"]
    assert c["final"]["source_known_rows"]==24
    assert c["final_incident_specific"]["all_incident_specific_conditions_met"]


def test_complete_transport_still_held_by_shadow_risk(cases):
    for c in cases.values():
        final=c["final"]
        assert final["source_complete"] and final["conditions"]["ledger_reconciles_at_point"]
        assert final["unmet_conditions"]==["complete_source_aware_nav","shadow_gate_allows"]
        assert final["status"]=="hold_freeze_new_simulated_submissions"
        assert not final["automatic_repair_performed"] and not final["actual_action_performed"]


def test_independent_checkpoint_and_trace_pins_fail_closed(inputs):
    for key in ("checkpoint_state_sha256","checkpoint_trace_sha256","risk_trace_sha256","transport_receipt_sha256","risk_receipt_sha256"):
        p=copy.deepcopy(inputs[0])
        p[key]="0"*64
        with pytest.raises(ValueError,match="checkpoint or control trace"):
            study(p,*inputs[1:])


def test_detection_must_not_include_future_or_omit_available_wire(inputs):
    p=copy.deepcopy(inputs[0])
    p["cases"][0]["detected"]["as_of"]="2026-01-01T09:00:14Z"
    with pytest.raises(ValueError,match="future frame"):
        study(p,*inputs[1:])
    p=copy.deepcopy(inputs[0])
    p["cases"][0]["detected"]["as_of"]="2026-01-01T09:00:15Z"
    with pytest.raises(ValueError,match="omitted earlier"):
        study(p,*inputs[1:])


def test_incident_label_without_detection_evidence_rejected(inputs):
    p=copy.deepcopy(inputs[0])
    p["cases"][0]["detected"]={"wire_sequence":36,"as_of":"2026-01-01T09:00:14.400000000Z"}
    with pytest.raises(ValueError,match="lacks declared detection evidence"):
        study(p,*inputs[1:])


def test_duplicate_class_and_live_mode_refused(inputs):
    p=copy.deepcopy(inputs[0])
    p["cases"][1]["class"]=p["cases"][0]["class"]
    with pytest.raises(ValueError):
        parse_plan(p)
    p=copy.deepcopy(inputs[0])
    p["mode"]="actual"
    with pytest.raises(ValueError):
        parse_plan(p)


def test_independent_inputs_and_repeat_receipt(inputs,tmp_path):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    data=copy.deepcopy(inputs[3])
    data["initial_cash_cents"]+=1
    with pytest.raises(ValueError):
        study(*inputs[:3],data,*inputs[4:])
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    for forbidden in (b'"order_id"',b'"command_id"',b'"event_id"',b'"ending_cash_cents"',b'"holdings_lots"'):
        assert forbidden not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["case_count"]==4
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_incident_recovery.py"),"run",
         "--plan",str(FIX/"paper_incident_recovery_plan.json"),"--expected-plan-sha256",PLAN,
         "--transport",str(FIX/"paper_transport_sandbox_plan.json"),"--expected-transport-sha256",TRANSPORT,
         "--risk",str(FIX/"paper_risk_plan.json"),"--expected-risk-sha256",RISK,
         "--export",str(FIX/"paper_neutral_export.json"),"--expected-export-sha256",EXPORT,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
