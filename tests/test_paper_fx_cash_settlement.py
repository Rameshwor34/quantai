"""Generated oriented FX minor-unit and separate settlement leg evidence tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.paper_fx_cash_settlement.model import parse_fixture
from quantai.paper_fx_cash_settlement.replay import load_inputs, receipt_bytes, verify
from quantai.paper_fx_cash_settlement.review import evaluate, expected_destination, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="2a56fe4eb3470d9083392d7bd2598e15bae5db49294d02c09d10fcbf754585a2"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_fx_cash_settlement.json",P)


def variant(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def test_exact_minor_conventions_and_no_quote_cash(inputs):
    assert expected_destination(10000,2,0,Fraction(150))==15000
    assert expected_destination(2500,2,2,Fraction(11,10))==2750
    first,ob=study(*inputs)["windows"][:2]
    assert first["settled_cash_diagnostic_minor_by_currency"]=={"USD":20000,"EUR":5000,"JPY":1000}
    assert ob["settled_cash_diagnostic_minor_by_currency"]==first["settled_cash_diagnostic_minor_by_currency"]
    assert ob["gross_pending_debit_minor_by_currency"]=={"USD":10025,"EUR":2505,"JPY":0}
    assert ob["gross_pending_credit_minor_by_currency"]=={"USD":2750,"EUR":0,"JPY":15000}


def test_one_sided_both_directions_and_separate_fees(inputs):
    first,second=study(*inputs)["windows"][2:4]
    assert first["conversion_leg_state_counts"]["source_debit_only_destination_pending"]==1
    assert first["settled_cash_diagnostic_minor_by_currency"]["USD"]==9975
    assert first["observed_source_fee_minor_by_currency"]=={"USD":25,"EUR":0,"JPY":0}
    assert second["conversion_leg_state_counts"]=={"source_debit_only_destination_pending":1,
                                                   "destination_credit_only_source_pending":1}
    assert second["gross_pending_debit_minor_by_currency"]["EUR"]==2505
    assert second["gross_pending_credit_minor_by_currency"]["JPY"]==15000
    assert second["max_one_sided_observation_age_ns"]=="2000000000"


def test_failed_late_receipt_and_exact_final_balances(inputs):
    gap,jpy,eur,final=study(*inputs)["windows"][-4:]
    assert gap["failed_pending_leg_counts"]=={"source_debit":1}
    assert gap["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
    assert jpy["settled_cash_diagnostic_minor_by_currency"]["JPY"]==16000
    assert eur["outcome_counts"]["explicit_late_recovery_after_failed_leg"]==1
    assert final["conditional_generated_settled_cash_ledger_minor_by_currency"]=={"USD":12725,"EUR":2495,"JPY":16000}
    assert final["observed_source_fee_minor_by_currency"]=={"USD":25,"EUR":5,"JPY":0}
    assert final["outcome_counts"]["idempotent_fx_claim_redelivery"]==1


def test_quote_expiry_without_prior_fresh_evidence(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["expires_at"]="2026-01-12T09:00:02Z"
    r=variant(d)["windows"][1]
    assert r["outcome_counts"]["conversion_without_prior_fresh_oriented_quote_unknown"]==1
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None


def test_wrong_orientation_not_reciprocal_inferred(inputs):
    d=deepcopy(inputs[0])
    q=d["events"][0]
    q["from_currency"],q["to_currency"]="JPY","USD"
    r=variant(d)["windows"][1]
    assert r["outcome_counts"]["conversion_without_prior_fresh_oriented_quote_unknown"]==1


def test_fractional_minor_conversion_no_implicit_rounding(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["rate_numerator"]=151
    d["events"][0]["rate_denominator"]=3
    r=variant(d)["windows"][1]
    assert r["outcome_counts"]["fractional_or_mismatched_destination_minor_unknown"]==1
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None


def test_wrong_leg_amount_and_currency_withhold(inputs):
    d=deepcopy(inputs[0])
    d["events"][4]["signed_minor_delta"]=-10024
    r=variant(d)["windows"][2]
    assert r["outcome_counts"]["explicit_leg_amount_or_cash_feasibility_unknown"]==1
    assert r["settled_cash_diagnostic_minor_by_currency"]["USD"]==20000
    d=deepcopy(inputs[0])
    d["events"][4]["currency"]="JPY"
    assert variant(d)["windows"][2]["outcome_counts"]["repeated_distinct_or_wrong_currency_leg_unknown"]==1


def test_insufficient_local_cash_cannot_use_other_currency(inputs):
    d=deepcopy(inputs[0])
    d["opening_balances_minor"]["USD"]=10000
    r=variant(d)["windows"][2]
    assert r["outcome_counts"]["explicit_leg_amount_or_cash_feasibility_unknown"]==1
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
    assert r["settled_cash_diagnostic_minor_by_currency"]["EUR"]==5000


def test_conflicting_quote_or_duplicate_leg_not_reconciled(inputs):
    d=deepcopy(inputs[0])
    q=deepcopy(d["events"][0])
    q["rate_numerator"]=151
    d["events"].insert(1,q)
    r=variant(d)["windows"][1]
    assert r["quarantined_quote_count"]==1
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
    d=deepcopy(inputs[0])
    d["events"][-1]["signed_minor_delta"]=-2506
    r=variant(d)["windows"][-1]
    assert r["outcome_counts"]["conflicting_fx_claim_identity_unknown"]==1
    assert r["settled_cash_diagnostic_minor_by_currency"]["EUR"]==2495
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None


def test_future_source_and_failed_transfer_refused(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["source_at"]="2026-01-12T09:00:01Z"
    with pytest.raises(ValueError,match="clock invalid"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["events"][6]["signed_minor_delta"]=-2505
    with pytest.raises(ValueError,match="failed leg"):
        parse_fixture(d)


def test_future_suffix_does_not_change_prior_as_known_view(inputs):
    d=deepcopy(inputs[0])
    w=d["reviews"][2]
    before=evaluate(d,w)
    d["events"][-1]["signed_minor_delta"]=-9999
    assert evaluate(d,w)==before


def test_exact_receipt_replay_and_no_actual_conversion(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_fx_conversion_performed"] is False and r["cross_currency_valuation_or_settlement_guarantee"] is False
    f.write_bytes(raw.replace(b"12725",b"12726"))
    with pytest.raises(ValueError,match="exact FX claim recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
