"""Synthetic rounding interval and annual/missing support tests."""
from datetime import date
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from quantai.data import global_factor_source as ff
from quantai.research import ff_annual_rounding as m


def row(excess="0.00",rf="0.00"):
    return {**{k:D("0.00") for k in ff.FACTORS},"Mkt-RF":D(excess),"RF":D(rf)}


def fixture():
    return {date(1990,x,1):row() for x in range(1,13)},{date(1990,1,1):row()}


def test_quote_exact():
    assert m.quote(D("1.23"))==(F("1.225"),F("1.23"),F("1.235"))


@pytest.mark.parametrize("v",[D("NaN"),D("Infinity"),D("1.001"),1])
def test_quote_invalid(v):
    with pytest.raises(ValueError):
        m.quote(v)


def test_zero_center_and_uncertainty():
    a=m.growth([m.quote(D("0.00"))]*12)
    assert a[0]<0<a[2] and a[1]==0


def test_twelve_months():
    with pytest.raises(ValueError):
        m.growth([m.quote(D("1.00"))]*11)


def test_invalid_gross_lower():
    with pytest.raises(ValueError):
        m.growth([m.quote(D("-100.00"))]*12)


def test_exact_interval_edge():
    assert m.interval_state((F(0),F(0),F(1)),(F(1),F(2),F(3)))=="rounding_not_ruled_out"
    assert m.interval_state((F(0),F(0),F(1)),(F(2),F(2),F(3)))=="monthly_below_annual"
    assert m.interval_state((F(3),F(3),F(4)),(F(0),F(1),F(2)))=="monthly_above_annual"


def test_bad_interval():
    with pytest.raises(ValueError):
        m.interval_state((1,0,2),(0,1,2))


def test_excess_outer_bounds():
    assert m.subtract_conservative((1,2,3),(4,5,6))==(-5,-3,-1)


def test_point_rounding_not_equivalence():
    a=(F(0),F("0.001"),F("0.01"))
    b=(F(0),F("0.002"),F("0.01"))
    assert m.central_state(a,b)=="equal_after_cent_rounding"
    assert m.central_state(a,a)=="exact_equal"


def test_complete_and_rf():
    a,b=fixture()
    r=m.annual_comparison(a,b,1990)
    assert set(r["states"].values())=={"rounding_not_ruled_out"}


def test_disjoint_annual_falsification():
    a,b=fixture()
    b[date(1990,1,1)]=row("20.00")
    r=m.annual_comparison(a,b,1990)
    assert r["states"]["market_total"]=="monthly_below_annual"
    assert r["states"]["market_excess"]=="monthly_below_annual"
    assert r["states"]["risk_free"]=="rounding_not_ruled_out"


def test_missing_excess_rf_still_evaluated():
    a,b=fixture()
    a[date(1990,4,1)]["Mkt-RF"]=None
    r=m.annual_comparison(a,b,1990)
    assert r["states"]["risk_free"]=="rounding_not_ruled_out"
    assert r["states"]["market_total"]==r["states"]["market_excess"]=="withheld"


def test_missing_date_never_imputed():
    a,b=fixture()
    del a[date(1990,2,1)]
    assert set(m.annual_comparison(a,b,1990)["states"].values())=={"withheld"}


def test_annual_spread_missing_does_not_reconstruct():
    a,b=fixture()
    b[date(1990,1,1)]["SMB"]=None
    r=m.window(a,b,1990,2001)
    assert r["spread_support_only_no_reconstruction"]["SMB"]["full_monthly_but_missing_annual_years"]==1
    assert r["interval_states"]["risk_free"]["withheld"]==11


def test_wrong_schema():
    a,b=fixture()
    del a[date(1990,1,1)]["SMB"]
    with pytest.raises(ValueError):
        m.annual_comparison(a,b,1990)


@pytest.mark.parametrize("year",[1989,2026,True])
def test_unregistered_year(year):
    with pytest.raises(ValueError):
        m.annual_comparison({}, {}, year)
