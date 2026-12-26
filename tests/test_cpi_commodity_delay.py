"""Generated release-cutoff, CPI adjustment, placebo and common support contracts."""
from datetime import date
from decimal import Decimal

import pytest

from quantai.research import cpi_commodity_delay as m


@pytest.mark.parametrize(("day","delay","expected"),[(5,0,date(2023,12,1)),(5,3,date(2023,11,1)),
    (5,7,date(2023,11,1)),(10,0,date(2023,12,1)),(10,3,date(2023,12,1)),(10,7,date(2023,11,1))])
def test_strict_clock_scenarios(day,delay,expected):
    assert m.source_month(date(2024,1,1),day,delay)==expected


@pytest.mark.parametrize(("day","delay"),[(True,3),(6,3),(5,2),(5,True)])
def test_fixed_grid(day,delay):
    with pytest.raises(ValueError):
        m.source_month(date(2024,1,1),day,delay)


def test_no_future_month_available():
    for day in m.DAYS:
        for delay in m.DELAYS:
            assert m.source_month(date(2024,2,1),day,delay)<date(2024,2,1)


def cpi():
    a=date(2024,1,1)
    b=date(2024,2,1)
    return {m.TARGETS["NSA"]:{a:m.bls.Observation(1000,None),b:m.bls.Observation(1100,None)},
            m.TARGETS["SA"]:{a:m.bls.Observation(1000,None),b:m.bls.Observation(990,None)}}


def test_adjusted_and_unadjusted_separate():
    assert m.cpi_change(cpi(),date(2024,2,1))=={"NSA":1000,"SA":-100}


def test_missing_target_prior_no_bridge():
    a=cpi()
    a[m.TARGETS["SA"]][date(2024,1,1)]=m.bls.Observation(None,"shutdown_missing")
    assert m.cpi_change(a,date(2024,2,1)) is None


def commodity():
    # 2024 Jan issue; latest on day5 delay0=Dec23, older12m=Dec22.
    labels=(date(2023,11,1),date(2023,12,1),date(2022,11,1),date(2022,12,1))
    return {d:{s:Decimal(100+(10 if d.month==12 else 0)) for s in m.breadth.SERIES} for d in labels}


def test_clock_choice_and_older_same_month_label():
    a,s=m.candidate(commodity(),date(2024,1,1),5,0)
    assert s=="admitted"
    assert a["age"]==1 and set(a["current"].values())==set(a["older_12m"].values())=={1000}


def test_no_data_driven_fallback():
    a=commodity()
    del a[date(2023,12,1)]["gold"]
    assert m.candidate(a,date(2024,1,1),5,0)[1]=="current_commodity_break_or_missing"


def test_placebo_missing_withholds_same_support():
    a=commodity()
    del a[date(2022,12,1)]["gold"]
    assert m.candidate(a,date(2024,1,1),5,0)[1]=="placebo_commodity_break_or_missing"


def test_association_signed_exact():
    p=[(i,-i) for i in range(1,13)]
    a=m.association(p)
    assert a["signed_r_squared"]==[-1,1]
    assert a["sign_agreement"]==0 and a["positive_negative_opposite"]==12


def test_positive_association_and_tie():
    p=[(i,i) for i in range(12)]
    a=m.association(p)
    assert a["signed_r_squared"]==[1,1] and a["sign_agreement"]==12 and a["zero_in_either"]==1


def test_sparse_association_withheld():
    assert m.association([(i,i) for i in range(11)])["signed_r_squared"] is None


def test_constant_association_withheld():
    assert m.association([(i,1) for i in range(12)])["signed_r_squared"] is None


def test_empty_no_fake_zero_correlation():
    assert m.association([])["signed_r_squared"] is None


def test_year_delete_blocks_not_points():
    rows={}
    for year in (2023,2024):
        for month in range(1,13):
            y={"SA":month,"NSA":-month}
            x={"current":dict.fromkeys(m.breadth.GROUPS,month),"older_12m":dict.fromkeys(m.breadth.GROUPS,-month)}
            rows[date(year,month,1)]=(y,x)
    r=m.block_ranges(rows)
    assert all(x["remaining_n"]==12 for x in r["blocks"])
    a=r["ranges_not_confidence_intervals"]["SA|energy|current"]
    assert a["min"]==a["max"]==[1,1] and a["supported_blocks"]==2


def test_one_year_delete_withholds_no_range():
    rows={date(2023,month,1):({"SA":month,"NSA":month},
        {"current":dict.fromkeys(m.breadth.GROUPS,month),"older_12m":dict.fromkeys(m.breadth.GROUPS,month)})
        for month in range(1,13)}
    assert m.block_ranges(rows)["ranges_not_confidence_intervals"]["SA|energy|current"] is None


def test_fixed_windows_only():
    with pytest.raises(ValueError):
        m.window({}, {}, date(2023,1,1),date(2025,1,1))


def test_all_mode_intersection_not_per_mode():
    # January CPI target; only commodity age1 and its older control, not age2.
    a=date(2023,12,1)
    b=date(2024,1,1)
    y={sid:{a:m.bls.Observation(1000,None),b:m.bls.Observation(1010,None)} for sid in m.TARGETS.values()}
    r=m.window(y,commodity(),*m.WINDOWS[2])
    assert r["per_mode_own_support"]["day5_delay0"]==1
    assert r["per_mode_own_support"]["day5_delay3"]==0
    assert r["all_mode_common"]==0
