"""Independent generated outflow commitments, gross obligations and no-transfer evidence."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_cash_funding_review.model import parse_fixture
from quantai.paper_cash_funding_review.replay import load_inputs, receipt_bytes, verify
from quantai.paper_cash_funding_review.review import evaluate_window, study
from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="a08d05cfb7d94455d988c6b7c482285c355d35ae6ebf10d4dad8f3a05d3f6cf7"
S="359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6"
E="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"
A="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_cash_funding_review.json",P,F/"paper_settlement_boundary.json",S,
                       F/"paper_tiered_fee_parity.json",E,F/"paper_action_entitlement.json",A)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_hand_residual_uses_gross_payables_not_receivables(inputs):
    first=study(*inputs)["windows"][0]
    assert first["source_settled_cash_diagnostic_cents"]==50000
    assert first["source_gross_pending_payable_cents"]==2518
    assert first["source_gross_pending_receivable_excluded_cents"]==1549
    assert first["held_commitment_cents"]==46000
    assert first["conditional_residual_review_cents"]==482
    assert first["unheld_requested_cents"]==600
    assert first["fictional_unheld_request_excess_cents"]==118


def test_failed_and_overdue_separate_operational_block(inputs):
    rows=study(*inputs)["windows"]
    assert rows[2]["source_pending_failed_obligation_count"]==1
    assert rows[2]["operational_review_status"]=="withheld_failed_or_overdue_settlement"
    assert rows[4]["conditional_residual_review_cents"]==1031
    assert rows[4]["review_status"]=="fictional_arithmetic_constraints_met_only"
    assert rows[4]["operational_review_status"]=="withheld_failed_or_overdue_settlement"


def test_hold_persists_when_source_partial_and_exact_debit_once(inputs):
    partial,complete,final=study(*inputs)["windows"][-3:]
    assert partial["held_commitment_cents"]==47000
    assert partial["conditional_residual_review_cents"] is None
    assert complete["explicit_debited_cents"]==46000 and complete["held_commitment_cents"]==1000
    assert complete["outcome_counts"]["idempotent_cash_claim_redelivery"]==1
    assert complete["conditional_residual_review_cents"]==1031
    assert final["released_cents"]==1000 and final["rejected_cents"]==600
    assert final["conditional_residual_review_cents"]==2031
    assert final["corporate_action_or_collateral_cash_included"] is False
    assert final["actual_withdrawal_authorized"] is False


def test_overheld_existing_commitments_not_authorized(inputs):
    d=deepcopy(inputs[0])
    for row in d["events"]:
        if row["request_id"]=="request-a":
            row["amount_cents"]=48000
    first=variant(inputs,d)["windows"][0]
    assert first["conditional_residual_review_cents"]==-1518
    assert first["review_status"]=="fictional_existing_holds_or_buffer_shortfall"
    assert first["actual_withdrawal_authorized"] is False


def test_unknown_status_retains_hold_and_withholds(inputs):
    d=deepcopy(inputs[0])
    row=deepcopy(d["events"][1])
    row.update(id="unknown-a",kind="unknown_status",source_at="2026-01-05T09:31:10Z",observed_at="2026-01-05T09:31:10Z")
    d["events"].insert(2,row)
    first=variant(inputs,d)["windows"][0]
    assert first["held_commitment_cents"]==46000
    assert first["conditional_residual_review_cents"] is None
    assert first["outcome_counts"]["explicit_status_unknown_commitment_retained"]==1


def test_conflicting_debit_redelivery_not_double_counted(inputs):
    d=deepcopy(inputs[0])
    d["events"][-2]["amount_cents"]=46001
    final=variant(inputs,d)["windows"][-1]
    assert final["explicit_debited_cents"]==46000
    assert final["quarantined_request_count"]==1
    assert final["conditional_residual_review_cents"] is None


def test_wrong_debit_amount_no_implicit_release(inputs):
    d=deepcopy(inputs[0])
    d["events"][-3]["amount_cents"]=45999
    d["events"][-2]["amount_cents"]=45999
    final=variant(inputs,d)["windows"][-1]
    assert final["held_commitment_cents"]==46000
    assert final["explicit_debited_cents"]==0
    assert final["conditional_residual_review_cents"] is None


def test_debit_without_prior_hold_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"].pop(1)
    final=variant(inputs,d)["windows"][-1]
    assert final["outcome_counts"]["unsupported_request_transition_unknown"]==1
    assert final["explicit_debited_cents"]==0
    assert final["conditional_residual_review_cents"] is None


def test_partial_outflow_scope_withholds_even_complete_trade_cash(inputs):
    d=deepcopy(inputs[0])
    d["reviews"][0]["outflow_coverage"]="partial_generated_scope"
    first=variant(inputs,d)["windows"][0]
    assert first["held_commitment_cents"]==46000
    assert first["conditional_residual_review_cents"] is None


def test_future_append_cannot_retroactively_change_earlier_review(inputs):
    d=deepcopy(inputs[0])
    settlement=settlement_study(*inputs[2:])["windows"][0]
    w=d["reviews"][0]
    expected=evaluate_window(d,w,settlement)
    d["events"][-1]["amount_cents"]=99
    assert evaluate_window(d,w,settlement)==expected


def test_clock_and_independent_source_pin_fail_closed(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["source_at"]="2026-01-05T10:00:00Z"
    with pytest.raises(ValueError,match="clock invalid"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["settlement_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="settlement source differs"):
        variant(inputs,d)


def test_exact_receipt_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_withdrawal_authorized"] is False and r["pending_receivables_spent_or_netted"] is False
    f.write_bytes(raw.replace(b"2031",b"2032"))
    with pytest.raises(ValueError,match="exact funding recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
