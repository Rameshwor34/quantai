"""Boundary and exact arithmetic tests for retrospective issuer debt snapshots."""
from dataclasses import replace
from datetime import UTC, date, datetime
from fractions import Fraction

import pytest

from quantai.research.reit_debt_snapshot_review import (
    ALL_VARIABLE,
    BASIS,
    FACILITY_ONLY,
    UNIT,
    DebtSnapshot,
    compare,
    filing_label_status,
    review,
)


@pytest.fixture
def snapshot():
    return DebtSnapshot("TEST-ISSUER",date(2024,12,31),date(2025,2,25),
                        datetime(2025,2,24,17,44,51),UNIT,BASIS,
                        "900.0","125.0","880.0","124.9",ALL_VARIABLE,"125.0","1.3")


@pytest.mark.parametrize(("bp","cost","incorrect"), [
    (-200,"-2.5","-20.5"),(-100,"-1.25","-10.25"),(-25,"-.3125","-2.5625"),
    (0,"0","0"),(25,".3125","2.5625"),(100,"1.25","10.25"),(200,"2.5","20.5"),
])
def test_signed_shock_exact(snapshot,bp,cost,incorrect):
    r=review(snapshot,shock_bp=bp)
    assert Fraction(r["conditional_all_effective_variable_cost_change"]) == Fraction(cost)
    assert Fraction(r["conditional_narrative_scope_cost_change"]) == Fraction(cost)
    assert Fraction(r["incorrect_all_principal_cost_change"]) == Fraction(incorrect)
    assert Fraction(r["incorrect_minus_all_variable_cost_change"]) == Fraction(incorrect)-Fraction(cost)
    assert Fraction(r["effective_variable_share"]) == Fraction(5,41)


def test_narrative_scope_not_all_variable(snapshot):
    s=replace(snapshot,sensitivity_scope=FACILITY_ONLY,sensitivity_principal="90.0",reported_100bp_cost="0.9")
    r=review(s,shock_bp=100)
    assert r["narrative_scope"]==FACILITY_ONLY
    assert r["narrative_excluded_variable_principal"]=="35"
    assert Fraction(r["conditional_narrative_scope_cost_change"])==Fraction("0.9")
    assert Fraction(r["conditional_all_effective_variable_cost_change"])==Fraction("1.25")
    assert r["narrative_100bp_matches"]


def test_source_mismatch_preserved(snapshot):
    r=review(replace(snapshot,reported_100bp_cost="1.2"),shock_bp=100)
    assert not r["narrative_100bp_matches"]
    assert r["narrative_100bp_reported"]=="6/5"
    assert r["narrative_100bp_expected_rounded"]=="13/10"
    assert r["narrative_100bp_rounded_difference"]=="-1/10"


def test_fair_value_is_not_shocked_principal(snapshot):
    r=review(snapshot,shock_bp=100)
    assert r["fixed_fair_minus_principal"]=="-20"
    assert r["variable_fair_minus_principal"]=="-1/10"
    assert r["total_fair_minus_principal"]=="-201/10"
    for key in ("actual_annual_interest_cost_change","actual_refinancing","actual_swap_value_change",
                "actual_equity_return","actual_historical_receipt"):
        assert r[key] is None


@pytest.mark.parametrize(("principal","expected"),[("124.9","1.2"),("125.0","1.3"),("125.1","1.3")])
def test_half_up_source_precision(snapshot,principal,expected):
    s=replace(snapshot,variable_principal=principal,sensitivity_principal=principal,reported_100bp_cost=expected)
    assert review(s,shock_bp=100)["narrative_100bp_matches"]


def test_zero_variable_allowed(snapshot):
    s=replace(snapshot,variable_principal="0.0",variable_fair_value="0.0",
              sensitivity_principal="0.0",reported_100bp_cost="0.0")
    r=review(s,shock_bp=100)
    assert r["effective_variable_share"]=="0"
    assert r["conditional_all_effective_variable_cost_change"]=="0"
    assert r["narrative_100bp_matches"]


@pytest.mark.parametrize("changes",[
    {"issuer":""},{"issuer":"issuer missing identity"},{"unit":"USD"},{"basis":"fair_value"},
    {"period_end":date(2025,2,24)},{"filing_date":date(2025,2,23)},
    {"acceptance_label":datetime(2025,2,24,tzinfo=UTC)},
    {"fixed_principal":900.0},{"fixed_principal":"900"},{"fixed_principal":"900.00"},
    {"fixed_principal":"-900.0"},{"fixed_principal":"NaN"},{"fixed_principal":"009.0"},
    {"variable_principal":"100.0"},{"variable_fair_value":None},{"fixed_fair_value":"-1.0"},
    {"sensitivity_scope":"unknown"},{"sensitivity_principal":"124.0"},
    {"sensitivity_principal":"125.1"},{"sensitivity_principal":None},
    {"fixed_principal":"0.0"},{"reported_100bp_cost":"1.25"},
    {"fixed_principal":"0.0","variable_principal":"0.0","fixed_fair_value":"0.0",
     "variable_fair_value":"0.0","sensitivity_principal":"0.0","reported_100bp_cost":"0.0"},
])
def test_invalid_input_rejected(snapshot,changes):
    with pytest.raises(ValueError):
        replace(snapshot,**changes)


@pytest.mark.parametrize("bp",[True,100.0,"100",1001,-1001,None])
def test_invalid_shock_rejected(snapshot,bp):
    with pytest.raises(ValueError):
        review(snapshot,shock_bp=bp)


def test_adjacent_scope_change_withholds_reported_delta(snapshot):
    prior=replace(snapshot,period_end=date(2023,12,31),filing_date=date(2024,2,25),
                  acceptance_label=datetime(2024,2,25,16),variable_principal="205.0",
                  sensitivity_scope=FACILITY_ONLY,sensitivity_principal="150.0",reported_100bp_cost="1.5")
    r=compare(prior,snapshot)
    assert r["effective_variable_principal_change"]=="-80"
    assert Fraction(r["conditional_all_variable_100bp_sensitivity_change"])==Fraction("-.8")
    assert not r["issuer_narrative_scope_comparable"]
    assert r["reported_100bp_cost_change"] is None
    assert r["causal_rate_effect"] is None
    assert r["actual_earnings_change"] is None
    same_scope=replace(prior,sensitivity_scope=ALL_VARIABLE,sensitivity_principal="205.0",reported_100bp_cost="2.1")
    assert Fraction(compare(same_scope,snapshot)["reported_100bp_cost_change"])==Fraction("-.8")
    with pytest.raises(ValueError):
        compare(snapshot,prior)
    with pytest.raises(ValueError):
        compare(prior,replace(snapshot,issuer="OTHER"))


@pytest.mark.parametrize(("day","expected"),[
    (date(2024,12,31),"before_filing_date_label"),
    (date(2025,2,24),"before_filing_date_label"),
    (date(2025,2,25),"same_filing_date_intraday_availability_unknown"),
    (date(2025,2,26),"after_filing_date_label_not_actual_receipt"),
])
def test_filing_date_not_receipt(snapshot,day,expected):
    r=filing_label_status(snapshot,day)
    assert r["status"]==expected
    assert not r["actual_historical_availability_verified"]
    assert r["actual_historical_receipt"] is None


def test_actual_issuer_scope_and_component_oracle():
    from scripts.audit_realty_income_debt_snapshot import audit, snapshots
    result=audit()
    assert result["distinct_year_end_snapshots"]==4
    assert result["independent_decimal_checks"]==216
    assert result["separately_displayed_component_checks"]==5
    assert len(result["shock_results"])==36
    actual=[review(s,shock_bp=100) for s in snapshots()]
    assert [Fraction(r["conditional_all_effective_variable_cost_change"]) for r in actual] == [
        Fraction("27.29"),Fraction("12.644"),Fraction("11.302"),Fraction("20.234")]
    assert Fraction(actual[0]["conditional_narrative_scope_cost_change"])==Fraction("20.272")
    assert actual[0]["narrative_scope"]==FACILITY_ONLY
    assert all(r["narrative_100bp_matches"] for r in actual)
    assert result["actual_realized_interest_cost_or_equity_return"] is None
