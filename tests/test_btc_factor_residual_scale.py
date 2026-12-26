"""Generated exact score, split chronology, calibration and control contracts."""
from datetime import date
from fractions import Fraction

import pytest

from quantai.research import btc_factor_residual_scale as m


def fixture():
    t=date(2024,1,1)
    p={m.native.shift(t,i):(i,2*i+3) for i in range(-50,1)}
    return t,p


def test_exact_fit_24():
    a=m.fit([(i,2*i+3) for i in range(24)])
    assert a==(3,2,26)


def test_constant_and_short_withhold():
    assert m.fit([(1,i) for i in range(24)]) is None
    assert m.fit([(i,i) for i in range(23)]) is None


def test_fixed_empirical_rank_not_max():
    assert m.radius([Fraction(i) for i in range(12)])==10


@pytest.mark.parametrize("bad",[[Fraction(0)]*11,[Fraction(-1)]*12,[Fraction(0)]*13])
def test_invalid_calibration_radius(bad):
    with pytest.raises(ValueError):
        m.radius(bad)


def test_score_width_and_boundary():
    a=m.interval(Fraction(3),Fraction(1),Fraction(2))
    assert a["covered"] and a["width"]==4 and a["score"]==4
    assert not a["above"] and not a["below"]


def test_score_outside_penalty():
    a=m.interval(Fraction(5),Fraction(1),Fraction(2))
    assert a["above"] and not a["covered"] and a["score"]==44
    b=m.interval(Fraction(-3),Fraction(1),Fraction(2))
    assert b["below"] and b["score"]==44


def test_negative_radius_rejected():
    with pytest.raises(ValueError):
        m.interval(Fraction(1),Fraction(1),Fraction(-1))


def test_shifted_control_center():
    t,p=fixture()
    a=(Fraction(3),Fraction(2),Fraction(0))
    assert m.center(a,p,t,"aligned_ex_post")==3
    assert m.center(a,p,t,"older_12m")==-21
    assert m.center(a,p,t,"unconditional")==0


def test_target_and_last_month_cannot_influence_width():
    t,p=fixture()
    a=m.observation(p,t)
    p[t]=(1000,-500)
    p[m.native.shift(t,-1)]=(9999,-9999)
    b=m.observation(p,t)
    assert all(a[k]["width"]==b[k]["width"] for k in m.MODES)
    assert a["aligned_ex_post"]["score"]!=b["aligned_ex_post"]["score"]


def test_calibration_does_not_refit():
    t,p=fixture()
    a=m.observation(p,t)
    p[m.native.shift(t,-2)]=(2,99999)
    b=m.observation(p,t)
    assert a["aligned_ex_post"]["abs_residual"]==b["aligned_ex_post"]["abs_residual"]
    assert a["older_12m"]["abs_residual"]==b["older_12m"]["abs_residual"]


def test_train_gap_withholds():
    t,p=fixture()
    del p[m.native.shift(t,-20)]
    p[m.native.shift(t,-60)]=(1,5)
    assert m.observation(p,t) is None


def test_calibration_gap_withholds():
    t,p=fixture()
    del p[m.native.shift(t,-3)]
    assert m.observation(p,t) is None


def test_missing_target_withholds():
    t,p=fixture()
    del p[t]
    assert m.observation(p,t) is None


def test_stale_center_missing():
    t,p=fixture()
    del p[m.native.shift(t,-12)]
    assert m.center((Fraction(0),Fraction(1),Fraction(0)),p,t,"older_12m") is None


def test_same_support_score_pair():
    t,p=fixture()
    a=m.observation(p,t)
    s=m.stats([a])["modes"]
    assert s["aligned_ex_post"]["coverage_n"]==1
    assert s["aligned_ex_post"]["mean_width_bp"]==[0,1]
    assert s["aligned_ex_post"]["mean_interval_score_bp"]==[0,1]
    assert s["unconditional"]["wins_ties_losses_vs_unconditional"]==[0,1,0]


def test_no_data_not_zero_coverage():
    assert m.stats([])=={"n":0,"modes":None}


def test_calendar_block_delete():
    t,p=fixture()
    a=m.observation(p,t)
    x={date(y,k,1):a for y in (2020,2021,2022) for k in range(1,13)}
    r=m.block_delete(x)
    assert len(r["blocks"])==3
    assert all(b["remaining_n"]==24 and b["descriptive_support"] for b in r["blocks"])


def test_sparse_block_range_withheld():
    t,p=fixture()
    a=m.observation(p,t)
    r=m.block_delete({date(2024,1,1):a})
    assert r["ranges_not_intervals"]["aligned_ex_post"] is None


def test_custom_window_rejected():
    with pytest.raises(ValueError):
        m.window({},date(2020,2,1),date(2022,12,1))


def test_all_regions_common_support():
    t,p=fixture()
    panels={k:dict(p) for k in m.native.REGIONS}
    # Target t itself disappears in Japan; common never exceeds own support.
    del panels["japan"][t]
    r=m.window(panels,*m.native.WINDOWS[-1])
    assert r["all_region_mode_common"]<=r["own_support"]["japan"]
    assert all(v["same_support"]["n"]==r["all_region_mode_common"] for v in r["regions"].values())
