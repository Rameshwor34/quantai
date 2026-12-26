"""Explicit generated settlement reversals, recovery and historical evidence checks."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_cash_funding_review.review import study as funding_study
from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.paper_settlement_revisions.model import parse_fixture
from quantai.paper_settlement_revisions.replay import load_inputs, receipt_bytes, verify
from quantai.paper_settlement_revisions.review import evaluate_window, original_claims, study
from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="bc7085fd6a4fbb23aa3266a61046e666d2f61d7ff72ca75179c65d67370552b7"
U="a08d05cfb7d94455d988c6b7c482285c355d35ae6ebf10d4dad8f3a05d3f6cf7"
S="359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6"
E="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"
A="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_settlement_revisions.json",P,F/"paper_cash_funding_review.json",U,
                       F/"paper_settlement_boundary.json",S,F/"paper_tiered_fee_parity.json",E,
                       F/"paper_action_entitlement.json",A)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_buy_reversal_restores_pending_payable_and_units(inputs):
    gap,rev,late,rebook,dup=study(*inputs)["windows"]
    assert gap["conditional_revised_generated_settlement_ledger"] is None
    assert gap["explicit_net_correction_cash_delta_cents"]==0
    assert rev["explicit_net_correction_cash_delta_cents"]==502
    assert rev["restored_pending_gross_payable_cents"]==502
    assert rev["restored_pending_net_units"]=={"ALPHA":0,"BETA":10}
    assert rev["conditional_revised_generated_settlement_ledger"]=={"cash_cents":49533,"units":{"ALPHA":5,"BETA":0}}
    assert late["conditional_revised_generated_settlement_ledger"] is None
    assert rebook["conditional_revised_generated_settlement_ledger"]=={"cash_cents":49031,"units":{"ALPHA":5,"BETA":10}}
    assert dup["outcome_counts"]["idempotent_correction_redelivery"]==1


def test_sell_reversal_restores_receivable_and_negative_pending_units(inputs):
    d=deepcopy(inputs[0])
    for r in d["correction_observations"]:
        r["original_settlement_id"]="b-7"
        r["fill_ordinal"]=7
        r["cash_delta_cents"]=-517 if r["kind"]=="reverse" else 517
        r["signed_units_delta"]=10 if r["kind"]=="reverse" else -10
    rev=variant(inputs,d)["windows"][1]
    assert rev["restored_pending_gross_receivable_cents"]==517
    assert rev["restored_pending_net_units"]=={"ALPHA":0,"BETA":-10}
    assert rev["conditional_revised_generated_settlement_ledger"]=={"cash_cents":48514,"units":{"ALPHA":5,"BETA":20}}


def test_prior_receipts_preserved_and_funding_not_reasserted(inputs):
    original=settlement_study(*inputs[4:])
    funding=funding_study(*inputs[2:])
    r=study(*inputs)
    assert r["historical_evidence_rewritten"] is False
    assert settlement_study(*inputs[4:])==original and funding_study(*inputs[2:])==funding
    assert all(w["current_funding_review_required"] and w["revised_funding_residual_cents"] is None for w in r["windows"])


def test_wrong_delta_not_inferred_or_applied(inputs):
    d=deepcopy(inputs[0])
    d["correction_observations"][0]["cash_delta_cents"]=501
    row=variant(inputs,d)["windows"][1]
    assert row["outcome_counts"]["explicit_full_delta_mismatch_unknown"]==1
    assert row["conditional_revised_generated_settlement_ledger"] is None
    assert row["settled_cash_diagnostic_cents"]==49031


def test_rebook_requires_exact_prior_reversal_identity(inputs):
    d=deepcopy(inputs[0])
    d["correction_observations"][1]["reversal_id"]="other-reversal"
    d["correction_observations"][2]["reversal_id"]="other-reversal"
    row=variant(inputs,d)["windows"][-1]
    assert row["outcome_counts"]["rebook_without_prior_exact_reversal_unknown"]==1
    assert row["restored_pending_gross_payable_cents"]==502
    assert row["conditional_revised_generated_settlement_ledger"] is None


def test_unsupported_notice_not_reverse(inputs):
    d=deepcopy(inputs[0])
    row=d["correction_observations"][0]
    row.update(kind="unsupported_notice",cash_delta_cents=0,signed_units_delta=0)
    r=variant(inputs,d)["windows"][1]
    assert r["outcome_counts"]["unsupported_notice_no_inferred_effect"]==1
    assert r["explicit_net_correction_cash_delta_cents"]==0
    assert r["conditional_revised_generated_settlement_ledger"] is None


def test_conflicting_duplicate_rebook_withholds_ledger(inputs):
    d=deepcopy(inputs[0])
    d["correction_observations"][-1]["cash_delta_cents"]=-503
    r=variant(inputs,d)["windows"][-1]
    assert r["outcome_counts"]["conflicting_correction_identity_unknown"]==1
    assert r["settled_cash_diagnostic_cents"]==49031
    assert r["conditional_revised_generated_settlement_ledger"] is None


def test_unknown_original_identity_does_not_create_obligation(inputs):
    d=deepcopy(inputs[0])
    d["correction_observations"][0]["original_settlement_id"]="nonexistent"
    r=variant(inputs,d)["windows"][1]
    assert r["outcome_counts"]["unmatched_original_identity_unknown"]==1
    assert r["restored_pending_gross_payable_cents"]==0
    assert r["conditional_revised_generated_settlement_ledger"] is None


def test_late_rebook_cannot_modify_prior_as_known_review(inputs):
    d=deepcopy(inputs[0])
    original=settlement_study(*inputs[4:])["windows"][-1]
    funding=funding_study(*inputs[2:])["windows"][-1]
    claims=original_claims(inputs[4],fee_study(*inputs[6:8]),original)
    w=d["reviews"][1]
    before=evaluate_window(d,w,original,funding,claims)
    d["correction_observations"][-1]["cash_delta_cents"]=-900
    assert evaluate_window(d,w,original,funding,claims)==before


def test_clock_future_and_unsupported_amount_refused(inputs):
    d=deepcopy(inputs[0])
    d["correction_observations"][0]["source_at"]="2026-01-09T10:00:00Z"
    with pytest.raises(ValueError,match="chronology"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["correction_observations"][0]["kind"]="unsupported_notice"
    with pytest.raises(ValueError,match="unsupported notice"):
        parse_fixture(d)


def test_independent_prior_receipt_and_review_clock_refused(inputs):
    d=deepcopy(inputs[0])
    d["expected_receipts"]["settlement"]="0"*64
    with pytest.raises(ValueError,match="predecessor receipts"):
        variant(inputs,d)
    d=deepcopy(inputs[0])
    d["original_review_at"]="2026-01-08T12:09:00Z"
    with pytest.raises(ValueError,match="original settlement"):
        variant(inputs,d)


def test_exact_receipt_and_nonexecution(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_reversal_or_payment_performed"] is False and r["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"49533",b"49534"))
    with pytest.raises(ValueError,match="exact correction recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
