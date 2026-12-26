"""Exact bridge claims, evidence scope, and portability adversarial tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_activity_readonly.compare import study as activity_study
from quantai.paper_evidence_chain.replay import load_inputs, receipt_bytes, verify
from quantai.paper_evidence_chain.review import classify, file_pin, study
from quantai.paper_provider_readonly.compare import study as status_study
from quantai.paper_statement_revision.review import study as revision_study
from quantai.paper_statement_windows.review import study as window_study

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="a334529fa4bbb99bd25aaffe44f6cff5c76fb522d79a16ce7f0df1c81c4aca6a"
NAMES=dict(status="paper_provider_readonly.json",activity="paper_activity_readonly.json",neutral="paper_neutral_export.json",
           signals="multi_paper_signals.json",quotes="multi_paper_quotes.json",windows_plan="paper_statement_windows.json",
           revision_plan="paper_statement_revision_plan.json",revision_capture="paper_statement_revision_capture.json")


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_evidence_chain_plan.json",P,{k:F/v for k,v in NAMES.items()})


@pytest.fixture(scope="module")
def receipts(inputs):
    a,s,n,signals,quotes,ap,sp,np,sigp,qp,paperp,neutralp,statusp=inputs[2]
    assert ap and statusp
    return (status_study(s,n,signals,quotes,sp,np,sigp,qp,paperp,neutralp),
            activity_study(*inputs[2]),window_study(*inputs[3]),revision_study(*inputs[4]),s,a,inputs[4][1])


def test_independent_historical_and_current_labels(inputs):
    p=study(*inputs)
    assert p["historical_label"]=="exact_generated_historical_reconciliation_only"
    assert all(p["historical_reconciliation_gates"].values())
    assert p["current_label"]=="revision_requires_review_no_current_reconciliation"
    assert p["current_account_reconciliation_available"] is False
    assert p["actual_execution_authorized"] is False
    assert p["pooled_safety_score"] is None


def test_stage_dependency_identity_and_negative_evidence(inputs):
    p=study(*inputs)
    s,a,w,r=p["stages"]
    assert s["known_evidence"]["status_quantity_average_match_orders"]==8
    assert a["known_evidence"]["matched_explicit_shares"]==9
    assert a["dependency_receipt_sha256"]["order_status"]==s["receipt_sha256"]
    assert r["dependency_receipt_sha256"]["statement_windows"]==w["receipt_sha256"]
    counts=r["known_evidence"]["identity_comparison_counts"]
    assert counts["identity_conflict_unknown"]==1
    assert counts["absent_from_complete_revision_not_proof_of_reversal"]==1
    assert r["unknown_evidence"]["unsupported_correction_or_bust"]=={"BUST":1,"CORR":1}
    assert r["negative_evidence"]["changed_claims"]==1


def test_pending_windows_retained_not_pooled(inputs):
    w=study(*inputs)["stages"][2]["unknown_evidence"]["window_evidence"]
    assert len(w)==7
    assert w[0]["quantity_comparison_counts"]["pending_or_unknown_activity_capture"]==2
    assert w[1]["quantity_comparison_counts"]["pending_status_capture"]==2
    assert w[-2]["fee_status"]=="unknown_fee_scope_or_late_capture"
    assert all(not x["ledger_available_at_window"] for x in w[:-1])
    assert w[-1]["ledger_available_at_window"]


def test_independent_body_pin_even_if_plan_rehashed(inputs):
    p=deepcopy(inputs[0])
    p["receipts"]["revision"]="0"*64
    with pytest.raises(ValueError,match="stage receipt"):
        study(p,file_pin(p),*inputs[2:])


def test_plan_source_pin_rejected(inputs):
    p=deepcopy(inputs[0])
    p["files"]["activity"]="0"*64
    with pytest.raises(ValueError,match="chain source pins"):
        study(p,file_pin(p),*inputs[2:])


def test_shared_source_not_silently_swapped(inputs):
    w=list(deepcopy(inputs[3]))
    w[2]["account_coverage"]="partial_generated_scope"
    with pytest.raises(ValueError,match="cross-stage shared source"):
        study(*inputs[:3],tuple(w),inputs[4])


def test_cross_capture_clock_refused(receipts):
    x=deepcopy(receipts)
    x[3]["prior_capture_at"]="2026-01-02T09:00:02Z"
    with pytest.raises(ValueError,match="chronology"):
        classify(*x)


def test_missing_status_identity_gate_withheld(receipts):
    x=deepcopy(receipts)
    x[0]["comparison"]["unknown_expected_order_count"]=1
    gates,historical=classify(*x)
    assert not gates["exact_order_identity_scope"] and not historical


def test_fee_unknown_gate_withheld(receipts):
    x=deepcopy(receipts)
    x[1]["comparison"]["fee_comparison"]="unknown_incomplete_or_unsupported_fee_scope"
    gates,historical=classify(*x)
    assert not gates["exact_explicit_fill_and_fee_scope"] and not historical


def test_quantity_different_and_ledger_commitment_withheld(receipts):
    x=deepcopy(receipts)
    x[1]["comparison"]["explicit_matched_fill_aggregates"]["explicit_delta_shares"]=8
    x[3]["historical_prior_conditional_ledger_sha256"]="0"*64
    gates,historical=classify(*x)
    assert not gates["exact_cross_source_quantity_and_order_coverage"]
    assert not gates["exact_prior_window_ledger_commitment_agreement"] and not historical


def test_prior_exact_window_commitment_required(receipts):
    x=deepcopy(receipts)
    x[3]["historical_prior_window_sha256"]="0"*64
    with pytest.raises(ValueError,match="prior window"):
        classify(*x)


def test_redaction_and_exact_portable_replay(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    for forbidden in (b"00000000-0000-4000",b"buy-a",b'"cash_cents"',b'"holdings_lots"',b'"price_cents_per_share"'):
        assert forbidden not in raw
    path=tmp_path/"evidence.json"
    path.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(path,expected,*inputs)["actual_execution_authorized"] is False
    path.write_bytes(raw.replace(b"revision_requires_review_no_current_reconciliation",b"approved"))
    with pytest.raises(ValueError,match="recomputation"):
        verify(path,hashlib.sha256(path.read_bytes()).hexdigest(),*inputs)
