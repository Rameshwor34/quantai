"""FRN actual term, settlement lockout, daily precision and auction projection boundaries."""
from datetime import date, datetime
from fractions import Fraction as F

import pytest

from quantai.research.treasury_frn_review import (
    BillAuction,
    accrued_interest,
    active_bill,
    daily_interest_per100,
    effective_schedule,
    payments,
    preceding_business_days,
    projected_price,
)


def bill(a,i,m,d):
    return BillAuction(date.fromisoformat(a),date.fromisoformat(i),date.fromisoformat(m),F(d))


def test_shortened_bill_distinct_index_and_discount():
    a=bill("2024-11-25","2024-11-29","2025-02-27","4.415")
    assert (a.maturity-a.issue).days==90
    assert a.index_percent()==F("4.464274429")
    assert a.index_percent()!=a.discount_percent
    naive=F("4.415")/(1-F("4.415")*91/36000)
    assert abs(a.index_percent()-naive)>F("0.0001")


@pytest.fixture
def cohort():
    bills=(
        bill("2024-10-21","2024-10-24","2025-01-23","4.510"),
        bill("2024-10-28","2024-10-31","2025-01-30","4.490"),
        bill("2024-11-04","2024-11-07","2025-02-06","4.440"),
        bill("2024-11-12","2024-11-14","2025-02-13","4.420"),
        bill("2024-11-18","2024-11-21","2025-02-20","4.420"),
        bill("2024-11-25","2024-11-29","2025-02-27","4.415"),
        bill("2024-12-02","2024-12-05","2025-03-06","4.400"),
        bill("2024-12-09","2024-12-12","2025-03-13","4.300"),
        bill("2024-12-16","2024-12-19","2025-03-20","4.250"),
        bill("2024-12-23","2024-12-26","2025-03-27","4.240"),
    )
    expected=frozenset(b.auction for b in bills)
    settlements=tuple(date.fromisoformat(s) for s in ("2024-10-31","2024-11-29","2024-12-27"))
    holidays=frozenset(date.fromisoformat(s) for s in ("2024-11-11","2024-11-28","2024-12-25"))
    return bills,expected,settlements,holidays


@pytest.mark.parametrize(("day","expected"),[
    ("2024-10-31","2024-10-21"),("2024-11-01","2024-10-28"),
    ("2024-11-25","2024-11-18"),("2024-11-26","2024-11-18"),("2024-11-29","2024-11-18"),
    ("2024-11-30","2024-11-25"),("2024-12-24","2024-12-16"),
    ("2024-12-27","2024-12-16"),("2024-12-28","2024-12-23"),
])
def test_reset_lockout_effective_after_settlement(cohort,day,expected):
    s=effective_schedule(*cohort)
    assert active_bill(s,date.fromisoformat(day)).auction==date.fromisoformat(expected)


def test_historical_issued_and_reopening_exact_accrual(cohort):
    s=effective_schedule(*cohort)
    bills,expected,settlements,closed=cohort
    plain=effective_schedule(bills,expected,(),closed)
    dated=settlements[0]
    for end,ai,wrong_delta in zip(settlements,("0","0.378098425","0.734046998"),
                                 ("0","-0.000104067","-0.000204961"),strict=True):
        assert accrued_interest(s,dated,end,F(".205"))==F(ai)
        assert accrued_interest(plain,dated,end,F(".205"))-F(ai)==F(wrong_delta)


@pytest.mark.parametrize(("end","index","ai","margin","clean","dirty","wrong"),[
    ("2024-10-31","4.562008160","0","0.205","100.000000","100.000000","100.000000"),
    ("2024-11-29","4.469941665","0.378098425","0.170","100.061766","100.439864","100.061766"),
    ("2024-12-27","4.296153819","0.734046998","0.140","100.112855","100.846902","100.112856"),
])
def test_actual_projected_auction_display(end,index,ai,margin,clean,dirty,wrong):
    r=projected_price(dated=date(2024,10,31),maturity=date(2026,10,31),
                      settlement=date.fromisoformat(end),index_percent=F(index),spread_percent=F(".205"),
                      discount_margin_percent=F(margin),accrued_per100=F(ai))
    assert r["clean_per100"]==F(clean)
    assert r["dirty_pv_display_per100"]==F(dirty)
    assert r["conditional_invoice_from_displayed_clean_plus_accrued"]==F(clean)+F(ai)
    assert r["unrounded_factor_clean_display_counterfactual"]==F(wrong)
    assert r["actual_future_coupon"] is None and r["actual_investor_settlement"] is None


def test_government_2012_reopening_worked_example():
    # 31 CFR Part 356 Appendix B, dated public regulatory example, not a real historical quote.
    r=projected_price(dated=date(2012,7,31),maturity=date(2014,7,31),settlement=date(2012,8,31),
                      index_percent=F(".105027876"),spread_percent=F(".120"),
                      discount_margin_percent=F(".100"),accrued_per100=F(".019432992"))
    assert r["clean_per100"]==F("100.038740")
    assert r["dirty_pv_display_per100"]==F("100.058173")


@pytest.mark.parametrize(("idx","s","expected"),[
    ("0.095022819","0.120","0.000597286"),("0.095022819","-0.15","0"),
    ("0","0","0"),("4.562008160","0.205","0.013241689"),
])
def test_daily_rounding_and_zero_floor(idx,s,expected):
    assert daily_interest_per100(F(idx),F(s))==F(expected)


def test_calendar_month_end_quarters_not_business_date_roll():
    p=payments(date(2024,10,31),date(2026,10,31))
    assert len(p)==8 and p[1]==date(2025,4,30) and p[-1]==date(2026,10,31)
    with pytest.raises(ValueError):
        payments(date(2024,10,30),date(2026,10,31))
    with pytest.raises(ValueError):
        payments(date(2024,10,31),date(2026,10,30))


@pytest.mark.parametrize(("settlement","closed","expected"),[
    ("2024-10-31",frozenset(),("2024-10-29","2024-10-30")),
    ("2024-11-29",frozenset({date(2024,11,28)}),("2024-11-26","2024-11-27")),
    ("2024-12-27",frozenset({date(2024,12,25)}),("2024-12-24","2024-12-26")),
])
def test_business_day_lockout(settlement,closed,expected):
    assert preceding_business_days(date.fromisoformat(settlement),closed)==tuple(map(date.fromisoformat,expected))


def test_missing_duplicate_auction_and_overlapping_lockout_rejected(cohort):
    bills,expected,settlements,closed=cohort
    for bad in ((bills[:-1],expected,settlements,closed),
                ((bills[0],*bills),expected,settlements,closed),
                (bills,expected,(settlements[1],settlements[0]),closed),
                (bills,expected,(date(2024,10,30),date(2024,10,31)),closed)):
        with pytest.raises(ValueError):
            effective_schedule(*bad)


@pytest.mark.parametrize("value",[F(-1),F(26),4.51,True])
def test_nonvalidated_bill_discount(value):
    with pytest.raises(ValueError):
        BillAuction(date(2024,10,21),date(2024,10,24),date(2025,1,23),value)


def test_bad_dates_or_unknown_prior_fixing(cohort):
    with pytest.raises(ValueError):
        BillAuction(datetime(2024,10,21),date(2024,10,24),date(2025,1,23),F("4.51"))
    with pytest.raises(ValueError):
        bill("2024-10-21","2024-10-24","2024-12-19","4.51")
    s=effective_schedule(*cohort)
    with pytest.raises(ValueError):
        active_bill(s,date(2024,10,21))
    with pytest.raises(ValueError):
        accrued_interest(s,date(2024,11,1),date(2024,10,31),F(".205"))


@pytest.mark.parametrize("changes",[
    {"settlement":date(2025,2,1)},{"accrued_per100":F("0.1234567891")},
    {"accrued_per100":F(-1)},{"discount_margin_percent":F(6)},{"index_percent":F(-1)},
    {"spread_percent":F(-6)},
])
def test_invalid_projection_inputs(changes):
    params=dict(dated=date(2024,10,31),maturity=date(2026,10,31),settlement=date(2024,11,29),
                index_percent=F("4.469941665"),spread_percent=F(".205"),
                discount_margin_percent=F(".170"),accrued_per100=F(".378098425"))
    params.update(changes)
    with pytest.raises(ValueError):
        projected_price(**params)
