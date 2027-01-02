"""Exact fixed-day ACT/360 reference checks and coverage boundaries."""
from datetime import date, datetime
from fractions import Fraction

import pytest

from quantai.research.sofr_compounding_review import (
    compound_reference,
    expected_business_dates,
    index_ratio_bounds,
    rounded_half_up,
)


@pytest.fixture
def cohort():
    # Wednesday 3 Jul = early close is still a fixing; Thursday full close.
    a,b,c,d=map(date.fromisoformat,("2024-07-03","2024-07-04","2024-07-05","2024-07-08"))
    business=expected_business_dates(a,d,frozenset({b}))
    return {a:500,c:510,d:520},business,a,b,c,d


def test_holiday_and_weekend_simple_with_business_compound(cohort):
    r,business,a,_,_,d=cohort
    x=compound_reference(r,business,a,d)
    factor=(1+Fraction(500*2,3600000))*(1+Fraction(510*3,3600000))
    assert x["factor"]==factor
    assert x["days"]==5
    assert x["annualized_percent"]==(factor-1)*7200
    assert x["incorrect_calendar_day_compound_annualized_percent"]>x["annualized_percent"]
    assert x["actual_historical_receipt"] is None and x["executed_funding_cost"] is None


def test_partial_holiday_start_clips_previous_fixing(cohort):
    r,business,a,b,c,d=cohort
    x=compound_reference(r,business,b,d)
    f=(1+Fraction(500,3600000))*(1+Fraction(510*3,3600000))
    assert x["factor"]==f
    assert x["segments"][0]==(a,b,c,1)


@pytest.mark.parametrize(("start","span"),[("2024-07-05",3),("2024-07-06",2),("2024-07-07",1)])
def test_weekend_partial_start(cohort,start,span):
    r,business,_,_,c,d=cohort
    x=compound_reference(r,business,date.fromisoformat(start),d)
    assert x["factor"]==1+Fraction(r[c]*span,3600000)
    assert x["days"]==span


def test_end_rate_not_used(cohort):
    r,business,a,_,_,d=cohort
    x=compound_reference(r,business,a,d)
    r[d]=-500
    assert compound_reference(r,business,a,d)["factor"]==x["factor"]


def test_missing_fixing_never_converted_to_holiday(cohort):
    r,business,a,_,c,d=cohort
    del r[c]
    with pytest.raises(ValueError,match="missing or extra"):
        compound_reference(r,business,a,d)


def test_extra_fixing_on_closed_day_refused(cohort):
    r,business,a,b,_,d=cohort
    r[b]=500
    with pytest.raises(ValueError,match="missing or extra"):
        compound_reference(r,business,a,d)


@pytest.mark.parametrize("v",[True,1.0,"500",10001,-10001,None])
def test_invalid_bp(cohort,v):
    r,business,a,_,c,d=cohort
    r[c]=v
    with pytest.raises(ValueError):
        compound_reference(r,business,a,d)


@pytest.mark.parametrize(("start","end"),[
    ("2024-07-02","2024-07-08"),("2024-07-08","2024-07-08"),
    ("2024-07-08","2024-07-05"),("2024-07-03","2024-07-06"),("2024-07-03","2024-07-09"),
])
def test_invalid_window_refused(cohort,start,end):
    r,business,*_=cohort
    with pytest.raises(ValueError):
        compound_reference(r,business,date.fromisoformat(start),date.fromisoformat(end))


def test_signed_negative_and_zero_fixing(cohort):
    r,business,a,_,c,d=cohort
    r[a]=-100
    r[c]=0
    x=compound_reference(r,business,a,d)
    assert x["factor"]==1-Fraction(200,3600000)<1
    assert x["annualized_percent"]<0


@pytest.mark.parametrize(("a","b","closed"),[
    (date(2024,7,5),date(2024,7,3),frozenset()),
    (datetime(2024,7,3),date(2024,7,5),frozenset()),
    (date(2024,7,3),date(2024,7,8),frozenset({date(2024,7,6)})),
    (date(2024,7,3),date(2024,7,8),frozenset({date(2024,7,2)})),
    (date(2024,7,3),date(2024,7,8),{date(2024,7,4)}),
])
def test_explicit_calendar_rejects_invalid_closures(a,b,closed):
    with pytest.raises(ValueError):
        expected_business_dates(a,b,closed)


@pytest.mark.parametrize(("v","places","expected"),[
    ("1.234565",5,"1.23457"),("-1.234565",5,"-1.23457"),("1.234564",5,"1.23456"),
    ("0",5,"0"),("2.5",0,"3"),("-2.5",0,"-3"),
])
def test_exact_rounding(v,places,expected):
    assert rounded_half_up(Fraction(v),places)==Fraction(expected)


def test_index_interval_contains_true_ratio():
    a,b=Fraction("1.12345678"),Fraction("1.12392345")
    bounds=index_ratio_bounds(a,b,3)
    actual_a=a+Fraction("0.000000004")
    actual_b=b-Fraction("0.000000004")
    assert bounds["lower_factor"]<=actual_b/actual_a<=bounds["upper_factor"]
    assert bounds["lower_factor"]<bounds["display_ratio"]<bounds["upper_factor"]
    assert bounds["display_ratio_annualized_percent"]==(b/a-1)*12000
    assert bounds["actual_historical_receipt"] is None


@pytest.mark.parametrize(("a","b","d"),[
    (Fraction(0),Fraction(1),1),(Fraction(1),Fraction(-1),1),
    (Fraction("1.000000001"),Fraction(1),1),(Fraction(1),Fraction("1.000000001"),1),
    (1.0,Fraction(1),1),(Fraction(1),Fraction(1),0),(Fraction(1),Fraction(1),True),
])
def test_invalid_index_precision_or_horizon(a,b,d):
    with pytest.raises(ValueError):
        index_ratio_bounds(a,b,d)
