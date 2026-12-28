"""Exact ADR split ratios and documentary FX/clock limits."""
from dataclasses import replace
from datetime import date, datetime, time
from fractions import Fraction as F

import pytest

from quantai.research.adr_ratio_documentary_review import (
    OrdinaryDividend,
    RatioChange,
    ReferenceFx,
    conditional_gross_entitlement,
    gross_reference_proxy,
    nominal_endpoints,
    split_reference_scenario,
)


@pytest.fixture
def change():
    return RatioChange(F(5),2,10,date(2021,9,30),date(2021,10,1),date(2021,9,3),date(2022,3,31))


def test_ads_quantity_not_split_twice(change):
    r=change.bridge(7)
    assert r["ordinary_pre"]==14 and r["ordinary_post"]=="70"
    assert r["hypothetical_ads_equivalent_post"]=="7"
    assert r["ratio_offset_preserves_ads_quantity"]
    assert r["actual_holder_units"] is None
    assert change.ratio_on(date(2021,9,30))==2
    assert change.ratio_on(date(2021,10,1))==10
    with pytest.raises(ValueError):
        change.ratio_on(date(2022,4,1))


def test_different_ratio_requires_actual_ads_change_evidence(change):
    r=replace(change,new_ordinary_per_ads=5).bridge(2)
    assert r["hypothetical_ads_equivalent_post"]=="4"
    assert not r["ratio_offset_preserves_ads_quantity"]
    assert r["actual_depositary_settlement"] is None


@pytest.mark.parametrize("change_fields",[
    {"ordinary_split":5},{"ordinary_split":F(0)},{"old_ordinary_per_ads":True},
    {"new_ordinary_per_ads":0},{"record":datetime(2021,9,30)},
    {"notice":date(2021,9,30)},{"effective":date(2021,9,29)},{"supported_through":date(2021,9,29)},
])
def test_invalid_ratio_changes(change,change_fields):
    with pytest.raises(ValueError):
        replace(change,**change_fields)


@pytest.mark.parametrize("units",[0,True,-1,1.0])
def test_invalid_ads_unit_count(change,units):
    with pytest.raises(ValueError):
        change.bridge(units)


def test_actual_interim_basis_precedes_split_even_when_paid_later(change):
    d=OrdinaryDividend(date(2021,9,30),date(2021,11,4),date(2021,11,25),F(120),"pre_split")
    p=conditional_gross_entitlement(change,d)
    assert p["ordinary_per_ads_on_record"]==2
    assert p["conditional_gross_jpy_per_ads"]=="240"
    assert p["normalized_post_split_jpy_per_ordinary"]=="24"
    assert p["actual_ads_payment_date"] is None and p["actual_holder_cash_usd"] is None
    with pytest.raises(ValueError):
        conditional_gross_entitlement(change,replace(d,basis="post_split"))


def test_actual_annual_basis_bridge(change):
    a=OrdinaryDividend(date(2021,9,30),date(2021,11,4),date(2021,11,25),F(120),"pre_split")
    b=OrdinaryDividend(date(2022,3,31),date(2022,5,11),date(2022,5,27),F(28),"post_split")
    x,y=conditional_gross_entitlement(change,a),conditional_gross_entitlement(change,b)
    assert F(x["conditional_gross_jpy_per_ads"])+F(y["conditional_gross_jpy_per_ads"])==520
    assert F(x["normalized_post_split_jpy_per_ordinary"])+F(y["normalized_post_split_jpy_per_ordinary"])==52
    with pytest.raises(ValueError):
        conditional_gross_entitlement(change,replace(b,basis="pre_split"))


@pytest.mark.parametrize("changes",[
    {"record":date(2021,11,5)},{"declared":date(2021,11,26)},{"effective":datetime(2021,11,25)},
    {"jpy_per_record_basis_ordinary":F(-1)},{"jpy_per_record_basis_ordinary":120},
    {"basis":"unknown"},
])
def test_invalid_dividend_record(changes):
    a=OrdinaryDividend(date(2021,9,30),date(2021,11,4),date(2021,11,25),F(120),"pre_split")
    with pytest.raises(ValueError):
        replace(a,**changes)


def test_holiday_missing_same_day_fx_never_backfilled():
    p=date(2021,11,25)
    fx=ReferenceFx(p,date(2021,11,29),None)
    r=gross_reference_proxy(F(240),p,fx)
    assert r["conditional_gross_usd_reference"] is None
    assert r["actual_holder_net_usd"] is None
    with pytest.raises(ValueError):
        gross_reference_proxy(F(240),p,ReferenceFx(date(2021,11,24),date(2021,11,29),F("115.34")))


def test_same_label_reference_not_depositary_fx():
    p=date(2022,5,27)
    r=gross_reference_proxy(F(280),p,ReferenceFx(p,date(2022,5,31),F("127.14")))
    assert F(r["conditional_gross_usd_reference"])==F("280")/F("127.14")
    assert r["actual_holder_net_usd"] is None and r["actual_historical_receipt"] is None


@pytest.mark.parametrize("changes",[
    {"effective":datetime(2022,5,27)},{"weekly_document":date(2022,5,27)},
    {"jpy_per_usd":0},{"jpy_per_usd":F(-1)},{"jpy_per_usd":127.14},
])
def test_invalid_reference(changes):
    a=ReferenceFx(date(2022,5,27),date(2022,5,31),F("127.14"))
    with pytest.raises(ValueError):
        replace(a,**changes)


def test_hypothetical_split_adr_notionally_flat_in_local_currency(change):
    before=ReferenceFx(date(2021,9,30),date(2021,10,4),F("111.50"))
    after=ReferenceFx(date(2021,10,1),date(2021,10,4),F("110.97"))
    x=split_reference_scenario(change,F(10000),F(2000),before,after)
    assert x["stale_ratio_relative_error"]=="-4/5"
    assert F(x["conditional_change_fraction"])==F("111.50")/F("110.97")-1
    assert x["actual_return"] is None
    with pytest.raises(ValueError):
        split_reference_scenario(change,F(10000),F(2100),before,after)


@pytest.mark.parametrize(("day","tokyo_close","noon_gap","close_gap"),[
    (date(2021,9,30),time(15),600,840),
    (date(2021,10,1),time(15),600,840),
    (date(2024,11,5),time(15,30),630,870),
])
def test_dated_tokyo_and_ny_clock_conventions(day,tokyo_close,noon_gap,close_gap):
    r=nominal_endpoints(day,known_tokyo_close=tokyo_close)
    assert r["NY_noon_minus_tokyo_minutes"]==noon_gap
    assert r["NY_close_minus_tokyo_minutes"]==close_gap
    assert not r["actual_synchronized_observations"]


@pytest.mark.parametrize(("day","tokyo_close"),[
    (date(2021,10,1),time(15,30)),(date(2024,11,5),time(15)),
    (date(2024,11,9),time(15,30)),(date(2024,11,5),time(14)),
])
def test_refuse_wrong_session_regime(day,tokyo_close):
    with pytest.raises(ValueError):
        nominal_endpoints(day,known_tokyo_close=tokyo_close)


def test_actual_documentary_receipt():
    from scripts.audit_toyota_adr_ratio import audit
    p=audit()
    assert p["normalized_annual_jpy_per_post_split_ordinary"]=="52"
    assert p["conditional_annual_gross_jpy_per_continuously_held_ads"]=="520"
    assert p["issuer_domestic_payment_reference_proxies"][0]["conditional_gross_usd_reference"] is None
    assert p["actual_net_usd_dividends"] is None
