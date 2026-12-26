"""Generated calendar, observed settlement, gross obligations and non-merging tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_action_entitlement.review import study as action_study
from quantai.paper_settlement_boundary.model import parse_fixture
from quantai.paper_settlement_boundary.replay import load_inputs, receipt_bytes, verify
from quantai.paper_settlement_boundary.review import evaluate_window, obligations, study
from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6"
S="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"
A="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_settlement_boundary.json",P,F/"paper_tiered_fee_parity.json",S,
                       F/"paper_action_entitlement.json",A)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_trade_economic_vs_settled_hand_oracle(inputs):
    close=study(*inputs)["windows"][0]
    assert close["trade_economic_cash_cents"]==49031
    assert close["settled_cash_diagnostic_cents"]==50000
    assert close["pending_gross_payable_cents"]==2518
    assert close["pending_gross_receivable_cents"]==1549
    assert close["trade_economic_units"]=={"ALPHA":5,"BETA":10}
    assert close["settled_units_diagnostic"]=={"ALPHA":0,"BETA":0}
    assert close["pending_net_units"]=={"ALPHA":5,"BETA":10}
    assert close["buying_power_or_available_cash_inferred"] is False


def test_failed_pending_and_late_recovery(inputs):
    windows=study(*inputs)["windows"]
    assert windows[2]["pending_failed_obligation_count"]==1
    assert windows[2]["settled_cash_diagnostic_cents"]==49492
    assert windows[3]["settled_cash_diagnostic_cents"]==50009
    assert windows[4]["pending_past_due_date_count"]==1
    assert windows[4]["pending_gross_payable_cents"]==502
    assert windows[4]["settled_cash_diagnostic_cents"]==49533
    assert windows[5]["conditional_generated_settled_ledger"] is None
    assert windows[6]["outcome_counts"]["observed_recovery_after_failed_settlement"]==1
    assert windows[6]["outcome_counts"]["idempotent_settlement_redelivery"]==1
    assert windows[6]["conditional_generated_settled_ledger"]=={"cash_cents":49031,"units":{"ALPHA":5,"BETA":10}}


def test_corporate_action_scope_not_composed_even_final(inputs):
    r=study(*inputs)
    assert r["action_opening_scope_incompatible_with_delayed_settlement"]
    assert r["windows"][3]["corporate_action_historical_review_separate"]["unpaid_dividend_entitlement_not_included_cents"]==30
    assert r["windows"][-1]["corporate_action_historical_review_separate"]["explicit_action_cash_credits_not_included_cents"]==47
    assert r["windows"][-1]["conditional_generated_settled_ledger"]["cash_cents"]==49031
    assert all(not w["corporate_action_cash_or_units_merged"] for w in r["windows"])


def test_explicit_calendar_due_validation(inputs):
    d=deepcopy(inputs[0])
    d["obligations"][0]["due_date"]="2026-01-06"
    with pytest.raises(ValueError,match="due date"):
        variant(inputs,d)
    d=deepcopy(inputs[0])
    d["calendars"][0]["sessions"].pop(1)
    with pytest.raises(ValueError,match="every consecutive"):
        parse_fixture(d)


def test_closed_session_explicit_settlement_withheld(inputs):
    d=deepcopy(inputs[0])
    # Keep observation chronology, but source falsely claims ALPHA closed day.
    d["settlement_observations"][3]["source_at"]="2026-01-06T12:00:00Z"
    final=variant(inputs,d)["windows"][-1]
    assert final["outcome_counts"]["settlement_scope_clock_or_identity_unknown"]>=1
    assert final["conditional_generated_settled_ledger"] is None


def test_explicit_wrong_cash_receipt_withheld(inputs):
    d=deepcopy(inputs[0])
    d["settlement_observations"][0]["cash_delta_cents"]=-507
    result=variant(inputs,d)["windows"][-1]
    assert result["outcome_counts"]["explicit_settlement_amount_or_units_discrepancy"]==1
    assert result["conditional_generated_settled_ledger"] is None


def test_conflicting_duplicate_not_double_booked(inputs):
    d=deepcopy(inputs[0])
    d["settlement_observations"][-1]["cash_delta_cents"]=-503
    result=variant(inputs,d)["windows"][-1]
    assert result["outcome_counts"]["conflicting_settlement_identity"]==1
    assert result["matched_settlement_count"]==7
    assert result["conditional_generated_settled_ledger"] is None


def test_failed_receipt_cannot_transfer_cash(inputs):
    d=deepcopy(inputs[0])
    d["settlement_observations"][1]["cash_delta_cents"]=-502
    with pytest.raises(ValueError,match="failed settlement"):
        parse_fixture(d)


def test_sell_without_settled_inventory_withholds(inputs):
    d=deepcopy(inputs[0])
    d["settlement_observations"].pop(0)
    result=variant(inputs,d)["windows"][-1]
    assert result["outcome_counts"]["settlement_inventory_or_cash_feasibility_unknown"]==1
    assert result["conditional_generated_settled_ledger"] is None


def test_future_row_not_used_in_prior_review(inputs):
    d=deepcopy(inputs[0])
    f=fee_study(*inputs[2:4])
    a=action_study(*inputs[4:6],*inputs[2:4])
    obs=obligations(d,f)
    w=d["reviews"][4]
    expected=evaluate_window(d,w,obs,50000,a)
    d["settlement_observations"][-1]["cash_delta_cents"]=-503
    assert evaluate_window(d,w,obs,50000,a)==expected


def test_independent_source_receipt_pin(inputs):
    d=deepcopy(inputs[0])
    d["action_source_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="predecessor receipt"):
        variant(inputs,d)


def test_exact_receipt_and_tampering(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(f,expected,*inputs)["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"49031",b"49032"))
    with pytest.raises(ValueError,match="exact settlement recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
