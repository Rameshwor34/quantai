"""Generated stale carry and mismatched predecessor direction controls."""
from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.research import cross_session_alignment as m


def fixture():
    a=date(2020,1,1)
    b=date(2020,1,2)
    c=date(2020,1,3)
    d=date(2020,1,6)
    axis=(a,b,c,d)
    values={k:{a:Fraction(10),b:Fraction(20),c:Fraction(15),d:Fraction(25)} for k in m.FAMILIES}
    del values["H10"][b]
    return axis,values


@pytest.mark.parametrize(("n","expected"),[(1,"positive"),(0,"zero"),(-1,"negative")])
def test_native_sign(n,expected):
    assert m.sign(Fraction(n))==expected


def test_latest_age_and_strict():
    a,b,c,d=fixture()[0]
    labels=(a,b,d)
    assert m.latest(labels,d,5)==d
    assert m.latest(labels,d,5,strict=True)==b
    assert m.latest(labels,d,3,strict=True) is None
    assert m.latest(labels,c,1)==b


@pytest.mark.parametrize("age",[0,2,6,True])
def test_bad_age(age):
    a=fixture()[0]
    with pytest.raises(ValueError):
        m.latest(a,a[0],age)


def test_false_fresh_carry_and_synthetic_zero():
    axis,values=fixture()
    r=m.carry_audit(axis,values,5)
    assert r["counts"]["naive_all_fields_present"]==4
    assert r["counts"]["strict_all_date_equal"]==3
    assert r["false_fresh_complete"]==1
    assert r["stale_fields_in_naive_complete"]["H10"]==1
    assert r["synthetic_zero_same_carried_endpoint"]["H10"]>=1


def test_equal_values_distinct_endpoint_not_carried():
    axis,values=fixture()
    values["ECB_USD_per_EUR"][axis[1]]=values["ECB_USD_per_EUR"][axis[0]]
    r=m.carry_audit(axis,values,5)
    assert r["equal_values_distinct_native_endpoints"]["ECB_USD_per_EUR"]>=1


def test_stale_age_limit_never_fills_beyond_cap():
    axis,values=fixture()
    del values["H10"][axis[2]]
    del values["H10"][axis[3]]
    assert m.carry_audit(axis,values,1)["counts"]["naive_incomplete"]==2
    assert m.carry_audit(axis,values,5)["counts"]["naive_incomplete"]==0


def test_joint_previous_endpoint_direction_flip():
    axis,values=fixture()
    r=m.pair_audit(axis,values)
    assert r["exact_current_labels"]==3
    assert r["counts"]["exact_current_joint_pair"]==2
    assert r["counts"]["joint_previous_is_adjacent_native_union"]==1
    assert r["counts"]["any_own_previous_endpoint_differs"]==1
    assert r["direction_flip_by_family"]["ECB_USD_per_EUR"]==1
    assert r["direction_flip_by_family"]["H10"]==0
    assert r["own_vs_joint_direction_matrix"]["ECB_USD_per_EUR"]["negative|positive"]==1


def test_long_joint_span_withheld():
    a=date(2020,1,1)
    b=a+timedelta(days=6)
    values={k:{a:Fraction(1),b:Fraction(2)} for k in m.FAMILIES}
    r=m.pair_audit((a,b),values)
    assert r["counts"]["joint_pair_span_excluded"]==1
    assert r["counts"].get("exact_current_joint_pair",0)==0


def test_prior_outside_window_not_used():
    axis,values=fixture()
    r=m.window(values,axis,*m.WINDOWS[0])
    assert r["native_union_targets"]==len(axis)
    assert r["pair_alignment"]["exact_current_labels"]==3


def test_fixed_window_only():
    with pytest.raises(ValueError):
        m.window({},(),date(2020,1,1),date(2021,12,31))


def test_no_joint_targets_no_direction():
    axis,values=fixture()
    values["H10"]={}
    r=m.pair_audit(axis,values)
    assert r["exact_current_labels"]==0
    assert sum(r["direction_flip_by_family"].values())==0
