"""Generated native union, robust scale and same-lag support contracts."""
from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.research import funding_basis_scale as m


def fixture():
    axis=tuple(date(2024,1,1)+timedelta(days=i) for i in range(60))
    clean={d:(100,100,0) for d in axis}
    status={d:"admitted" for d in axis}
    return axis,clean,status


def test_zero_mad():
    assert m.location_scale([7]*40)==(7,0)


def test_even_median_rational():
    assert m.location_scale([1]*20+[2]*20)==(Fraction(3,2),Fraction(1,2))


@pytest.mark.parametrize("bad",[[1]*39,[1]*41,[1]*39+[True],[1]*39+[1.0]])
def test_invalid_scale_support(bad):
    with pytest.raises(ValueError):
        m.location_scale(bad)


def test_fixed_strict_threshold_and_floors():
    a,p,_=fixture()
    p[a[50]]=(105,100,5)
    r=m.observation(a,p,50,2)
    assert r["flags"]=={"mad_floor0":True,"mad_floor1":True,"mad_floor2":False,"fixed_5bp":False}
    assert r["component_flags"]==(True,False)


def test_zero_deviation_not_flag():
    a,p,_=fixture()
    r=m.observation(a,p,50,2)
    assert not any(r["flags"].values())


def test_common_rate_level_movement_not_basis_change():
    a,p,_=fixture()
    p[a[50]]=(120,120,0)
    r=m.observation(a,p,50,2)
    assert r["component_flags"]==(True,True)
    assert not r["flags"]["mad_floor1"]


def test_target_intervening_label_does_not_fit():
    a,p,_=fixture()
    b=m.observation(a,p,50,2)
    p[a[49]]=(10000,0,10000)
    p[a[50]]=(10000,0,10000)
    c=m.observation(a,p,50,2)
    assert b["median"]==c["median"] and b["mad"]==c["mad"]


def test_known_missing_union_label_not_compressed():
    a,p,_=fixture()
    del p[a[20]]
    assert m.observation(a,p,50,2) is None


@pytest.mark.parametrize("lag",[0,1,3,True,2.0])
def test_invalid_lag(lag):
    a,p,_=fixture()
    with pytest.raises(ValueError):
        m.observation(a,p,50,lag)


def test_insufficient_prior_support_withheld():
    a,p,_=fixture()
    assert m.observation(a,p,39,2) is None


def test_native_union_flags_and_unmatched():
    a=date(2024,1,2)
    b=date(2024,1,3)
    c=date(2024,1,4)
    def r(d,foot=None,rev=False,pct=(1,2,3,4)):
        return m.ny.Rate(d,3,pct,rev,foot)
    axis,clean,status=m.native({"SOFR":{a:r(a),b:r(b,2,pct=None),c:r(c)},"OBFR":{a:r(a),b:r(b)}})
    assert axis==(a,b,c) and clean=={a:(3,3,0)}
    assert status[b]=="flagged_or_missing_percentile" and status[c]=="unmatched_native_label"


def test_joint_partition_and_scale_disagreement():
    a,p,_=fixture()
    p[a[50]]=(105,100,5)
    x=m.observation(a,p,50,2)
    p[a[51]]=(120,120,0)
    y=m.observation(a,p,51,2)
    s=m.stats([x,y])
    assert s["prior_MAD_zero_count"]==2
    assert s["flags"]["fixed_5bp"]["disagreement_vs_floor1"]==1
    assert sum(s["basis_sofr_obfr_primary_flag_partition"].values())==2
    assert s["basis_sofr_obfr_primary_flag_partition"]["110"]==1
    assert s["basis_sofr_obfr_primary_flag_partition"]["011"]==1


def test_empty_not_zero_mad():
    assert m.stats([])=={"n":0,"flags":None}


def test_year_delete_minimum():
    a,p,_=fixture()
    x=m.observation(a,p,50,2)
    r=m.year_delete({date(2024,1,1):x})
    assert r["primary_minus_fixed_flag_fraction_range_not_CI"] is None


def test_common_lag_support_not_own():
    a,p,s=fixture()
    r=m.window(a,p,s,*m.WINDOWS[1])
    assert r["lag_common"]<=min(r["own_support"].values())
    assert r["comparisons"]["2"]["n"]==r["comparisons"]["5"]["n"]==r["lag_common"]


def test_free_window_rejected():
    with pytest.raises(ValueError):
        m.window((),{}, {},date(2020,1,1),date(2021,12,31))
