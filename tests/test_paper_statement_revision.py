"""Independent statement-revision identity and prior immutability witness."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_statement_revision.replay import load_inputs, receipt_bytes, verify
from quantai.paper_statement_revision.review import file_pin, study
from quantai.paper_statement_windows.review import study as prior_study

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="c03cae157b2e311c452d3ba52d570fc8666472d20f5642c82488d1fb79bf35d8"
R="3fe9122db5090a996e17f261d651fc90e4fbf3f3255f68cf464ba89947e9b945"
PP="58fcdab6de5d64f4e12b316e96d05859d58a758655f21ac37b7e28731725bb71"
S="632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c"
A="216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_statement_revision_plan.json",P,F/"paper_statement_revision_capture.json",R,
                       F/"paper_statement_windows.json",PP,F/"paper_provider_readonly.json",S,
                       F/"paper_activity_readonly.json",A)


def variant(inputs,revision=None,plan=None):
    p=deepcopy(inputs[0] if plan is None else plan)
    r=deepcopy(inputs[1] if revision is None else revision)
    p["revision_activity_file_sha256"]=file_pin(r)
    return study(p,r,file_pin(p),file_pin(r),inputs[-1])


def test_exact_count_oracle(inputs):
    r=study(*inputs)
    assert r["identity_comparison_counts"]=={
        "unchanged_explicit_claim":5,"same_identity_changed_claim":1,"identity_conflict_unknown":1,
        "added_explicit_claim":3,"absent_from_complete_revision_not_proof_of_reversal":1}
    assert r["changed_field_counts"]=={"net_amount":1}
    assert (r["prior_unique_identities"],r["revision_unique_identities"])==(8,10)
    assert r["prior_identical_redelivery_rows"]==r["revision_identical_redelivery_rows"]==2
    assert r["review_status"]=="re_review_required"


def test_prior_ledger_commitment_preserved_and_not_current(inputs):
    original=prior_study(*inputs[-1])
    result=study(*inputs)
    after=prior_study(*inputs[-1])
    assert original==after
    assert original["windows"][-1]["conditional_generated_ledger"]["cash_cents"]==3467
    assert result["historical_prior_review_retained_not_current_assertion"]
    assert result["historical_evidence_rewritten"] is False
    assert result["reconciled_revision_ledger"] is None
    assert result["reversal_or_cash_effect_inferred"] is False


def test_bust_and_correction_only_notice(inputs):
    r=study(*inputs)
    assert r["revision_late_notice_rows"]==2
    assert r["unsupported_correction_or_bust_notice_counts"]=={"BUST":1,"CORR":1}
    assert r["reconciled_revision_ledger"] is None


def test_partial_revision_absence_unknown(inputs):
    r=deepcopy(inputs[1])
    r["fill_coverage"]="partial_generated_scope"
    v=variant(inputs,r)
    assert v["coverage_downgraded_fields"]==["fill_coverage"]
    assert v["identity_comparison_counts"]["missing_in_partial_revision_unknown"]==1
    assert "absent_from_complete_revision_not_proof_of_reversal" not in v["identity_comparison_counts"]
    assert v["review_status"]=="re_review_required"


def test_unchanged_independent_recapture_not_new_ledger(inputs):
    r=deepcopy(inputs[-1][2])
    r["as_of"]=inputs[1]["as_of"]
    for item in r["activities"]:
        item["observed_at"]="2026-01-03T09:00:00Z"
    v=variant(inputs,r)
    assert v["identity_comparison_counts"]=={"unchanged_explicit_claim":8}
    assert v["review_status"]=="same_explicit_claims_observed_no_new_ledger"
    assert v["reconciled_revision_ledger"] is None
    r["account_coverage"]="partial_generated_scope"
    assert variant(inputs,r)["review_status"]=="re_review_required"


def test_source_identity_binding(inputs):
    r=deepcopy(inputs[1])
    r["provider_status_file_sha256"]="0"*64
    with pytest.raises(ValueError,match="source identity"):
        variant(inputs,r)


def test_observation_cannot_backdate_new_capture(inputs):
    r=deepcopy(inputs[1])
    r["activities"][0]["observed_at"]="2026-01-02T09:00:03Z"
    with pytest.raises(ValueError,match="observe records after"):
        variant(inputs,r)


def test_period_does_not_admit_outside_fee(inputs):
    r=deepcopy(inputs[1])
    r["activities"][-1]["record"]["date"]="2026-01-03"
    with pytest.raises(ValueError,match="outside declared statement"):
        variant(inputs,r)


def test_independent_prior_review_receipt_must_match(inputs):
    p=deepcopy(inputs[0])
    p["prior_window_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="prior review"):
        variant(inputs,plan=p)


def test_wrong_pin_and_capture_mismatch(inputs):
    with pytest.raises(ValueError,match="pin"):
        study(*inputs[:2],"0"*64,*inputs[3:])
    p=deepcopy(inputs[0])
    p["revision_capture_at"]="2026-01-03T09:00:04Z"
    with pytest.raises(ValueError,match="capture clock"):
        variant(inputs,plan=p)


def test_prior_and_revision_time_ordering(inputs):
    p=deepcopy(inputs[0])
    p["revision_capture_at"]=p["prior_capture_at"]
    with pytest.raises(ValueError,match="chronology"):
        variant(inputs,plan=p)


def test_aggregate_receipt_replay_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b"10000000-0000-4000" not in raw
    assert b"00000000-0000-4000" not in raw
    path=tmp_path/"revision.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify(path,pin,*inputs)["actual_order_authorized"] is False
    path.write_bytes(raw.replace(b"re_review_required",b"approved"))
    with pytest.raises(ValueError,match="recomputation"):
        verify(path,hashlib.sha256(path.read_bytes()).hexdigest(),*inputs)
