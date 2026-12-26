"""Generated prior-fit placebo, missing calendar and fixed block contracts."""
from datetime import date
from fractions import Fraction

import pytest

from quantai.research import btc_factor_placebo as m


def fixture():
    axis=m.months(date(2020,1,1),date(2022,12,1))
    start=axis[0]
    p={m.native.shift(start,i):(i,3+2*i) for i in range(-40,36)}
    return p,axis


def test_axis_exact_full():
    _,axis=fixture()
    assert len(axis)==36 and axis[0]==date(2020,1,1) and axis[-1]==date(2022,12,1)


@pytest.mark.parametrize(("a","b"),[(date(2022,1,2),date(2023,1,1)),(date(2022,1,1),date(2021,1,1)),
    (date(2000,1,1),date(2020,1,1))])
def test_bad_axis(a,b):
    with pytest.raises(ValueError):
        m.months(a,b)


def test_placebo_frozen_coefficients():
    p,axis=fixture()
    r=m.row(p,axis,0)
    assert r["residual"]["aligned"]==0
    assert r["residual"]["prior_1m"]==2
    assert r["residual"]["prior_12m"]==24
    assert r["residual"]["cycle_12m"]==24
    assert r["residual"]["cycle_24m"]==48


def test_cycle_wrap_explicit():
    p,axis=fixture()
    r=m.row(p,axis,35)
    assert r["residual"]["cycle_12m"]==48
    assert r["residual"]["cycle_24m"]==24


def test_current_and_recent_do_not_refit():
    p,axis=fixture()
    original=m.params(p,axis[0])
    p[axis[0]]=(999999,-999999)
    p[m.native.shift(axis[0],-1)]=(-999999,999999)
    assert m.params(p,axis[0])==original


def test_future_placebo_only_changes_own_residual():
    p,axis=fixture()
    a=m.row(p,axis,0)
    p[axis[12]]=(9999,999)
    b=m.row(p,axis,0)
    assert a["baseline"]==b["baseline"]
    assert a["residual"]["aligned"]==b["residual"]["aligned"]
    assert a["residual"]["cycle_12m"]!=b["residual"]["cycle_12m"]


def test_prior_gap_withholds():
    p,axis=fixture()
    del p[m.native.shift(axis[0],-6)]
    assert m.row(p,axis,0) is None


def test_missing_shifted_factor_withholds():
    p,axis=fixture()
    del p[axis[24]]
    assert m.row(p,axis,0) is None


def test_compressed_calendar_rejected():
    p,axis=fixture()
    with pytest.raises(ValueError):
        m.row(p,axis[:10]+axis[11:],0)


def test_exact_pair_counts():
    p,axis=fixture()
    r=m.compare([m.row(p,axis,i) for i in range(len(axis))])
    assert r["n"]==36
    assert r["modes"]["aligned"]["abs_residual_less_equal_greater_than_baseline"]==[36,0,0]
    assert r["modes"]["aligned"]["mean_abs_difference_from_aligned_bp"]==[0,1]


def test_block_delete_uses_months_not_points():
    p,axis=fixture()
    r=m.block_delete([m.row(p,axis,i) for i in range(len(axis))],axis)
    assert len(r["blocks"])==3
    assert all(x["omitted_months"]==12 and x["remaining_n"]==24 for x in r["blocks"])
    assert r["ranges_not_confidence_intervals"]["aligned"]["negative"]==3


def test_partial_tail_block():
    _,axis=fixture()
    axis=m.months(axis[0],date(2023,4,1))
    a={"baseline":Fraction(1),"residual":dict.fromkeys(m.MODES,Fraction(0))}
    r=m.block_delete([a]*40,axis)
    assert len(r["blocks"])==4 and r["blocks"][-1]["omitted_months"]==4


def test_short_retained_block_withholds():
    axis=m.months(date(2020,1,1),date(2021,12,1))
    a={"baseline":Fraction(1),"residual":dict.fromkeys(m.MODES,Fraction(0))}
    r=m.block_delete([a]*24,axis)
    assert r["ranges_not_confidence_intervals"]["aligned"] is None


def test_inconsistent_block_support_rejected():
    _,axis=fixture()
    with pytest.raises(ValueError):
        m.block_delete([],axis)


def test_whole_cohort_withheld_on_any_missing_mode():
    p,axis=fixture()
    panels={r:dict(p) for r in m.native.REGIONS}
    del panels["japan"][axis[12]]
    r=m.window(panels,*m.native.WINDOWS[1])
    assert r["comparison"] is None and not r["common_complete_axis"]


def test_all_regions_full_support():
    p,_=fixture()
    r=m.window({k:dict(p) for k in m.native.REGIONS},*m.native.WINDOWS[1])
    assert r["common_complete_axis"]
    assert all(p["full"]["n"]==36 for p in r["comparison"].values())


def test_no_custom_window():
    with pytest.raises(ValueError):
        m.window({},date(2020,2,1),date(2022,12,1))


def test_empty_not_zero():
    assert m.compare([])["mean_abs_difference_from_baseline_bp"] is None
