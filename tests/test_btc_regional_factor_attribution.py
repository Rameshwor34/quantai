"""Generated monthly and exact OLS attribution contracts, no raw sources bundled."""
from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.research import btc_regional_factor_attribution as m


@pytest.mark.parametrize(("start","n","target"),[(date(2024,1,1),-1,date(2023,12,1)),(date(2024,1,1),12,date(2025,1,1)),
    (date(2024,12,1),1,date(2025,1,1))])
def test_month_shift(start,n,target):
    assert m.shift(start,n)==target


def test_nonstart_rejected():
    with pytest.raises(ValueError):
        m.shift(date(2024,1,2),1)


def complete():
    return {date(2024,1,31)+timedelta(days=i):Fraction(100+i) for i in range(30)}


def test_leap_month_exact_full_period():
    assert m.btc_month(complete(),date(2024,2,1))==2900


def test_interior_missing_day_rejects():
    p=complete()
    del p[date(2024,2,15)]
    assert m.btc_month(p,date(2024,2,1)) is None


def test_prior_endpoint_missing_rejects():
    p=complete()
    del p[date(2024,1,31)]
    assert m.btc_month(p,date(2024,2,1)) is None


def test_partial_boundary_rejects():
    p=complete()
    del p[date(2024,2,29)]
    assert m.btc_month(p,date(2024,2,1)) is None


def test_nonpositive_day_rejects():
    p=complete()
    p[date(2024,2,15)]=0
    assert m.btc_month(p,date(2024,2,1)) is None


def test_exact_ols():
    p=[(i,3+2*i) for i in range(36)]
    assert m.fit(p)==(3,2,38)


def test_constant_factor_withholds():
    assert m.fit([(1,i) for i in range(36)]) is None


def test_short_support_rejected():
    assert m.fit([(i,i) for i in range(35)]) is None


def rolling():
    t=date(2024,6,1)
    return t,{m.shift(t,-2-i):(i,3+2*i) for i in range(36)}


def test_rolling_fit_excludes_recent_and_target():
    t,p=rolling()
    p[t]=(20,43)
    assert m.row(p,t)==(2,5,0)
    p[m.shift(t,-1)]=(999999,-999999)
    p[m.shift(t,1)]=(999999,-999999)
    assert m.row(p,t)==(2,5,0)


def test_realized_target_factor_is_not_forecast():
    t,p=rolling()
    p[t]=(20,43)
    a=m.row(p,t)
    p[t]=(21,43)
    b=m.row(p,t)
    assert a[:2]==b[:2]
    assert b[2]==-2


def test_missing_prior_month_does_not_compress():
    t,p=rolling()
    p[t]=(20,43)
    del p[m.shift(t,-5)]
    p[m.shift(t,-38)]=(1,2)
    assert m.row(p,t) is None


def test_no_target_withholds():
    t,p=rolling()
    assert m.row(p,t) is None


def test_paired_abs_and_squared_residual_exact():
    a=m.stats([(Fraction(2),Fraction(5),Fraction(0)),(Fraction(-1),Fraction(2),Fraction(3))])
    assert a["n"]==2 and a["beta_median"]==[1,2]
    assert a["mean_abs_baseline_bp"]==[7,2]
    assert a["mean_abs_factor_residual_bp"]==[3,2]
    assert a["paired_mean_abs_difference_bp"]==[-2,1]
    assert a["mean_squared_baseline_bp2"]==[29,2]
    assert a["factor_abs_residual_less_equal_greater"]==[1,0,1]


def test_empty_not_zero_return():
    assert m.stats([])["beta_median"] is None


def test_free_window_rejected():
    with pytest.raises(ValueError):
        m.compare({},date(2016,1,1),date(2019,12,1))


def test_btc_source_pin(tmp_path):
    (tmp_path/"btc.csv").write_text("time,PriceUSD\n2020-01-01,100")
    with pytest.raises(ValueError,match="pin"):
        m.load_btc(tmp_path)


def test_malformed_header():
    with pytest.raises(ValueError,match="header"):
        m.parse_btc(b"time,PriceUSD,PriceUSD\n2020-01-01,100,100")


def test_common_support_not_independent_per_region():
    t=date(2015,1,1)
    p={m.shift(t,-2-i):(i,3+2*i) for i in range(36)}
    p[t]=(20,43)
    panels={r:dict(p) for r in m.REGIONS}
    del panels["japan"][m.shift(t,-5)]
    a=m.compare(panels,*m.WINDOWS[0])
    assert a["four_region_common"]==0
    assert a["regions"]["developed"]["own_support"]["n"]==1
    assert a["regions"]["developed"]["all_region_common_support"]["n"]==0
