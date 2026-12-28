"""Fiscal duration, rounded displays, revised comparison and catchup boundaries."""
from dataclasses import replace
from datetime import date, datetime
from fractions import Fraction

import pytest

from quantai.research.issuer_earnings_vintage_review import (
    EarningsDisplay,
    available_label,
    catchup_timing_review,
    display_review,
    period_bridge,
    revision_comparison,
)


@pytest.fixture
def original():
    return EarningsDisplay("FICTIONAL",date(2023,7,30),date(2023,10,28),13,date(2023,11,16),
                           "original_display",100,120,60,40,20,15,-4,11,"0.05")


def test_distinct_margin_denominators(original):
    r=display_review(original)
    assert r["gross_margin_percent"]=="40"
    assert Fraction(r["operating_margin_percent"])==Fraction(50,3)
    assert Fraction(r["net_margin_percent"])==Fraction(55,6)
    assert all(r["compatible_with_individual_million_rounding"].values())
    assert r["actual_tagged_fact"] is None


def test_documentary_rounding_residue_not_overwritten(original):
    r=display_review(replace(original,gross_margin=39,net_income=13))
    assert r["arithmetic_residuals"]=={"gross_minus_sales_less_cost":-1,"net_minus_pretax_plus_tax":2}
    assert r["compatible_with_individual_million_rounding"]=={
        "gross_minus_sales_less_cost":True,"net_minus_pretax_plus_tax":False}


def test_different_display_vintage_same_period(original):
    new=replace(original,document_day=date(2024,12,11),vintage="later_revised_comparative",
                cost_of_sales=62,gross_margin=38,operating_income=18,pretax_income=13,tax_contribution=-3,net_income=10)
    r=revision_comparison(original,new)
    assert r["signed_amount_differences_USD_million"]["net_income"]==-1
    assert r["gross_margin_rate_difference_bp"]=="-200"
    assert r["diluted_eps_difference_displayed"]=="0"
    assert not r["formal_SEC_amendment_verified"]
    assert r["exact_unrounded_financial_revision"] is None and r["actual_historical_receipt"] is None
    assert r["actual_earnings_surprise_vs_consensus"] is None


@pytest.mark.parametrize("change",[
    {"issuer":"OTHER"},{"document_day":date(2023,11,16)},{"vintage":"original_display"},
    {"start":date(2023,7,23),"end":date(2023,10,21)},
])
def test_invalid_revision_comparisons(original,change):
    n=replace(original,document_day=date(2024,12,11),vintage="later_revised_comparative")
    with pytest.raises(ValueError):
        revision_comparison(original,replace(n,**change))


@pytest.mark.parametrize("change",[
    {"issuer":""},{"start":datetime(2023,7,30)},{"weeks":14},{"weeks":True},
    {"end":date(2023,10,27)},{"document_day":date(2023,10,28)},{"vintage":"amendment"},
    {"net_sales":0},{"net_sales":121},{"net_sales":100.0},{"cost_of_sales":-1},
    {"gross_margin":True},{"net_income":None},{"pretax_income":10**10},
    {"diluted_eps":0.05},{"diluted_eps":"0.005"},{"diluted_eps":"NaN"},{"diluted_eps":"+0.05"},
])
def test_invalid_snapshot(original,change):
    with pytest.raises(ValueError):
        replace(original,**change)


@pytest.mark.parametrize(("day","state"),[
    (date(2023,11,15),"before_observed_document_label"),
    (date(2023,11,16),"same_date_intraday_order_unknown"),
    (date(2023,11,17),"later_than_observed_document_not_actual_receipt"),
])
def test_document_date_not_receipt(original,day,state):
    r=available_label(original,day)
    assert r["status"]==state and not r["actual_historical_availability_verified"]
    assert r["actual_historical_receipt"] is None


def test_fiscal_53_week_bridge_and_display_residual(original):
    y=replace(original,start=date(2023,1,29),weeks=39)
    q=replace(original,start=date(2023,10,29),end=date(2024,2,3),
              weeks=14,document_day=date(2024,2,27))
    a=replace(original,start=y.start,end=q.end,weeks=53,document_day=q.document_day,
              net_sales=200,total_revenue=240,cost_of_sales=120,gross_margin=80,
              operating_income=40,pretax_income=30,tax_contribution=-8,net_income=23)
    r=period_bridge(y,q,a)
    assert r["weeks"]==53
    assert r["annual_minus_sum_ytd_and_quarter_USD_million"]["net_income"]==1
    assert all(r["compatible_with_individual_million_rounding"].values())
    assert r["diluted_eps_bridge"] is None
    assert r["latest_observed_document_label"]=="2024-02-27"
    larger=period_bridge(y,q,replace(a,net_income=25))
    assert not larger["compatible_with_individual_million_rounding"]["net_income"]
    for bad in (replace(a,vintage="later_revised_comparative"),replace(a,issuer="OTHER"),
                replace(a,start=date(2023,1,22),end=date(2024,1,27))):
        with pytest.raises(ValueError):
            period_bridge(y,q,bad)


def test_catchup_timing_not_revised_income(original):
    d=replace(original,vintage="current_with_catchup")
    r=catchup_timing_review(d,13,9)
    assert r["conditional_own_quarter_adjustment_portion"]==4
    assert r["conditional_cost_if_prior_charge_separated"]==51
    assert r["conditional_gross_if_prior_charge_separated"]==49
    assert r["conditional_gross_margin_rate_effect_bp"]=="900"
    assert r["actual_revised_quarter_net_income"] is None
    assert r["prior_quarter_allocation"] is None


@pytest.mark.parametrize(("total","prior"),[(13,14),(-1,0),(13,-1),(61,9),(13.0,9),(13,True)])
def test_invalid_catchup_amounts(original,total,prior):
    with pytest.raises(ValueError):
        catchup_timing_review(replace(original,vintage="current_with_catchup"),total,prior)


def test_catchup_requires_documentary_class(original):
    with pytest.raises(ValueError):
        catchup_timing_review(original,13,9)


def test_actual_macys_isolated_source_arithmetic():
    from scripts.audit_macys_earnings_vintage import audit
    r=audit()
    assert r["independent_decimal_checks"]==36
    pairs=r["documentary_pairs"]
    assert [p["signed_amount_differences_USD_million"]["net_income"] for p in pairs]==[-2,-2,-57,-60]
    assert pairs[0]["diluted_eps_difference_displayed"]=="0"
    assert pairs[-1]["diluted_eps_difference_displayed"]=="-11/50"
    assert [p["annual_minus_sum_ytd_and_quarter_USD_million"]["net_income"] for p in r["period_bridges"]]==[1,0]
    assert all(all(p["compatible_with_individual_million_rounding"].values()) for p in r["period_bridges"])
    assert r["catchup_review"]["conditional_cost_if_prior_charge_separated"]==2855
    assert r["catchup_review"]["conditional_gross_if_prior_charge_separated"]==1887
    assert r["actual_as_issued_tagged_feature"] is None
