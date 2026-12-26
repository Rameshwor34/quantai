"""Regression tests for independent source-clock cash feasibility."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

from quantai.paper_fx_cash_settlement.model import parse_fixture
from quantai.paper_fx_cash_settlement.replay import load_inputs, receipt_bytes
from quantai.paper_fx_cash_settlement.review import evaluate, source_cash_bounds, study
from quantai.quote_stream.model import canonical

FIXTURES=Path(__file__).resolve().parents[1]/"scripts/fixtures"
PIN="2a56fe4eb3470d9083392d7bd2598e15bae5db49294d02c09d10fcbf754585a2"


def fixture():
    return load_inputs(FIXTURES/"paper_fx_cash_settlement.json",PIN)[0]


def variant(kind):
    d=fixture()
    d["opening_balances_minor"]["USD"]=8000
    debit,credit=d["events"][4:6]
    if kind=="valid_late_credit":
        credit["source_at"]="2026-01-12T09:00:06Z"
        credit["observed_at"]="2026-01-12T09:00:09Z"
        debit["source_at"]=debit["observed_at"]="2026-01-12T09:00:08Z"
    else:
        debit["observed_at"]="2026-01-12T09:00:09Z"
        if kind=="same_clock":
            debit["source_at"]=credit["source_at"]
    d["events"].sort(key=lambda e:e["observed_at"])
    parse_fixture(d)
    return d


def final(d):
    return evaluate(d,d["reviews"][-1])


def test_prior_false_positive_source_overdraft_is_withheld():
    d=variant("invalid_late_debit")
    r=final(d)
    assert r["settled_cash_diagnostic_minor_by_currency"]["USD"]==725
    assert r["source_clock_best_case_minimum_minor_by_currency"]["USD"]==-2025
    assert r["source_clock_worst_case_minimum_minor_by_currency"]["USD"]==-2025
    assert r["source_clock_feasibility_status_by_currency"]["USD"]=="negative_in_all_supported_orders"
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None


def test_prior_false_negative_late_observed_earlier_credit_now_reconciles():
    d=variant("valid_late_credit")
    r_before=evaluate(d,d["reviews"][3])
    assert r_before["settled_cash_diagnostic_minor_by_currency"]["USD"]==-2025
    assert r_before["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
    r=final(d)
    assert r["source_clock_best_case_minimum_minor_by_currency"]["USD"]==725
    assert r["source_clock_feasibility_status_by_currency"]["USD"]=="nonnegative_for_all_supported_orders"
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"]=={"USD":725,"EUR":2495,"JPY":16000}
    assert r["outcome_counts"]["explicit_matched_leg_transfer_observed"]==4


def test_same_source_clock_ambiguous_order_not_inferred():
    d=variant("same_clock")
    r=final(d)
    assert r["source_clock_best_case_minimum_minor_by_currency"]["USD"]==725
    assert r["source_clock_worst_case_minimum_minor_by_currency"]["USD"]==-2025
    assert r["source_clock_feasibility_status_by_currency"]["USD"]=="same_clock_order_ambiguous"
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"] is None


def test_safe_same_clock_all_orderings_and_independent_currencies():
    d=variant("same_clock")
    d["opening_balances_minor"]["USD"]=20000
    r=final(d)
    assert r["source_clock_best_case_minimum_minor_by_currency"]["USD"]==12725
    assert r["source_clock_worst_case_minimum_minor_by_currency"]["USD"]==9975
    assert set(r["source_clock_feasibility_status_by_currency"].values())=={"nonnegative_for_all_supported_orders"}
    assert r["conditional_generated_settled_cash_ledger_minor_by_currency"]=={"USD":12725,"EUR":2495,"JPY":16000}


def test_source_bounds_same_clock_order_invariant_and_endpoint():
    legs=[(1,"USD",-10),(1,"USD",7),(2,"USD",4),(1,"EUR",-4)]
    open_={"USD":5,"EUR":9}
    result=source_cash_bounds(open_,legs)
    assert result==source_cash_bounds(open_,list(reversed(legs)))
    cash,best,worst,status=result
    assert cash=={"USD":6,"EUR":5}
    assert best=={"USD":2,"EUR":5}
    assert worst=={"USD":-5,"EUR":5}
    assert status=={"USD":"same_clock_order_ambiguous","EUR":"nonnegative_for_all_supported_orders"}


def test_prefix_as_known_remains_unchanged_after_late_quote_credit():
    d=variant("valid_late_credit")
    w=d["reviews"][3]
    previous=evaluate(d,w)
    subset=deepcopy(d)
    subset["events"]=[r for r in subset["events"] if r["observed_at"]<=w["at"]]
    assert evaluate(subset,w)==previous
    assert previous["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
    assert final(d)["conditional_generated_settled_cash_ledger_minor_by_currency"] is not None


def test_unchanged_baseline_cash_and_v2_receipt_recompute():
    d,pin=load_inputs(FIXTURES/"paper_fx_cash_settlement.json",PIN)
    receipt=study(d,pin)
    assert receipt["schema"]=="quantai.generated-fx-cash-settlement.receipt.v2"
    assert receipt["windows"][-1]["conditional_generated_settled_cash_ledger_minor_by_currency"]=={"USD":12725,"EUR":2495,"JPY":16000}
    assert receipt_bytes(d,pin)==receipt_bytes(d,pin)
    assert receipt["actual_fx_conversion_performed"] is False


def test_adverse_fixture_exact_matches_reproducer_and_remains_unreconciled():
    d=variant("invalid_late_debit")
    fixture=FIXTURES/"paper_fx_source_chronology_adverse.json"
    pin=hashlib.sha256(canonical(d)+b"\n").hexdigest()
    observed,_=load_inputs(fixture,pin)
    assert observed==d
    assert final(observed)["conditional_generated_settled_cash_ledger_minor_by_currency"] is None
