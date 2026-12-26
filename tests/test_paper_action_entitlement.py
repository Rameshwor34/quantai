"""Generated split/record/payment clocks, exact rights and unknown-source checks."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_action_entitlement.model import parse_fixture
from quantai.paper_action_entitlement.replay import load_inputs, receipt_bytes, verify
from quantai.paper_action_entitlement.review import evaluate_window, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"
S="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_action_entitlement.json",P,F/"paper_tiered_fee_parity.json",S)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_split_effective_clock_and_late_notice(inputs):
    before,after,gap,fraction,*_=study(*inputs)["windows"]
    assert before["conditional_generated_whole_unit_cash_ledger"]["whole_units"]=={"ALPHA":5,"BETA":10}
    assert after["conditional_generated_whole_unit_cash_ledger"]["whole_units"]=={"ALPHA":10,"BETA":10}
    assert gap["observed_prefix_rows"]==2
    assert gap["conditional_generated_whole_unit_cash_ledger"] is None
    assert fraction["observed_whole_units_diagnostic"]=={"ALPHA":10,"BETA":3}
    assert fraction["unresolved_fractional_rights"]==[{"symbol":"BETA","fraction_units":{"numerator":1,"denominator":3}}]
    assert fraction["conditional_generated_whole_unit_cash_ledger"] is None


def test_exact_cil_and_dividend_record_payment_clocks(inputs):
    record,cil,late,final=study(*inputs)["windows"][-4:]
    assert record["unpaid_dividend_entitlements"][0]["amount_cents"]==30
    assert record["unpaid_dividend_entitlements"][0]["record_units"]==10
    assert record["explicit_cash_credits_diagnostic_cents"]==0
    assert cil["explicit_cash_credits_diagnostic_cents"]==17
    assert cil["unpaid_dividend_entitlements"][0]["payment_due_at_review"] is False
    assert late["unpaid_due_dividend_count"]==1
    assert late["conditional_generated_whole_unit_cash_ledger"] is None
    assert final["explicit_cash_credits_diagnostic_cents"]==47
    assert final["conditional_generated_whole_unit_cash_ledger"]=={"cash_cents":49078,"whole_units":{"ALPHA":10,"BETA":3}}
    assert final["outcome_counts"]["idempotent_notice_or_payment_redelivery"]==1


def test_no_automatic_cash_in_lieu_or_mark(inputs):
    r=study(*inputs)
    assert all(w["adjusted_nav_cents"] is None for w in r["windows"])
    assert r["adjusted_price_or_cash_in_lieu_rate_inferred"] is False
    d=deepcopy(inputs[0])
    d["events"].pop(3)
    final=variant(inputs,d)["windows"][-1]
    assert final["explicit_cash_credits_diagnostic_cents"]==30
    assert final["conditional_generated_whole_unit_cash_ledger"] is None


def test_future_append_cannot_change_earlier_review(inputs):
    d=deepcopy(inputs[0])
    early=d["reviews"][2]
    prior=evaluate_window( d,early)
    d["events"][-1]["amount_cents"]=99
    assert evaluate_window(d,early)==prior


def test_payment_amount_discrepancy_withholds_ledger(inputs):
    d=deepcopy(inputs[0])
    d["events"][-2]["amount_cents"]=31
    d["events"][-1]["amount_cents"]=31
    r=variant(inputs,d)["windows"][-1]
    assert r["outcome_counts"]["dividend_payment_amount_or_clock_discrepancy"]==1
    assert r["conditional_generated_whole_unit_cash_ledger"] is None
    assert r["explicit_cash_credits_diagnostic_cents"]==17


def test_fraction_scope_discrepancy_withholds_ledger(inputs):
    d=deepcopy(inputs[0])
    d["events"][3]["fraction_numerator"]=2
    result=variant(inputs,d)["windows"][-1]
    assert result["outcome_counts"]["fraction_payment_scope_discrepancy"]==1
    assert result["conditional_generated_whole_unit_cash_ledger"] is None


def test_conflicting_redelivery_not_double_credit(inputs):
    d=deepcopy(inputs[0])
    d["events"][-1]["amount_cents"]=31
    r=variant(inputs,d)["windows"][-1]
    assert r["outcome_counts"]["conflicting_event_identity"]==1
    assert r["explicit_cash_credits_diagnostic_cents"]==17
    assert r["conditional_generated_whole_unit_cash_ledger"] is None


def test_unsupported_action_unknown(inputs):
    d=deepcopy(inputs[0])
    e=d["events"][2]
    e["kind"]="unknown_action"
    del e["numerator"],e["denominator"]
    result=variant(inputs,d)["windows"][-1]
    assert result["outcome_counts"]["unsupported_action_unknown"]==1
    assert result["conditional_generated_whole_unit_cash_ledger"] is None


def test_payment_due_but_unobserved_does_not_credit_even_declared_complete(inputs):
    d=deepcopy(inputs[0])
    d["reviews"][-2]["payment_coverage"]="complete_generated_scope"
    r=variant(inputs,d)["windows"][-2]
    assert r["unpaid_due_dividend_count"]==1
    assert r["explicit_cash_credits_diagnostic_cents"]==17
    assert r["conditional_generated_whole_unit_cash_ledger"] is None


def test_future_observation_and_invalid_ratio_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"][3]["paid_at"]="2026-01-07T13:00:00Z"
    with pytest.raises(ValueError,match="not observable"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["events"][0]["denominator"]=0
    with pytest.raises(ValueError,match="denominator"):
        parse_fixture(d)


def test_opening_scope_and_independent_source_pin(inputs):
    d=deepcopy(inputs[0])
    d["opening"]["units"]["ALPHA"]=4
    with pytest.raises(ValueError,match="opening generated"):
        variant(inputs,d)
    d=deepcopy(inputs[0])
    d["source_fee_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="source fee witness"):
        variant(inputs,d)


def test_exact_receipt_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(f,expected,*inputs)["actual_execution_authorized"] is False
    f.write_bytes(raw.replace(b"49078",b"49079"))
    with pytest.raises(ValueError,match="independent recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
