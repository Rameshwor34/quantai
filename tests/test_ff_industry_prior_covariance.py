"""Generated exact covariance, fixed prior support, and contrast tests."""
from datetime import date
from fractions import Fraction

import pytest

from quantai.research import ff_industry_prior_covariance as m


def repeated(rows):
    return rows*18


def test_perfectly_opposing_cancel():
    a=m.risk_account(repeated([(1,-1,0),(-1,1,0)]))
    assert a["variance"]==0
    assert a["diagonal"]==Fraction(2,9)
    assert a["cross"]==-Fraction(2,9)
    assert a["var_reduction_vs_mean_individual"]==Fraction(2,3)
    assert sum(a["row_contributions"])==0


def test_perfect_identical_no_reduction():
    a=m.risk_account(repeated([(3,3,3),(-3,-3,-3)]))
    assert a["variance"]==9 and a["mean_individual_variance"]==9
    assert a["var_reduction_vs_mean_individual"]==0
    assert a["row_contributions"]==(3,3,3)


def test_btc_can_increase_equal_average_variance():
    a=m.risk_account(repeated([(1,1,1),(-1,-1,-1)]))
    b=m.risk_account(repeated([(1,1,1,9),(-1,-1,-1,-9)]))
    assert a["variance"]==1 and b["variance"]==9
    assert b["row_contributions"][-1]==Fraction(27,4)
    assert sum(b["row_contributions"])==b["variance"]


def test_negative_covariance_contribution_not_clipped():
    a=m.risk_account(repeated([(3,3,3,-1),(-3,-3,-3,1)]))
    assert a["row_contributions"][-1]<0
    assert sum(a["row_contributions"])==a["variance"]


@pytest.mark.parametrize("rows",[
    [(1,2,3)]*35,[(1,2)]*36,[(1,2,3,4,5)]*36,
    [(1,2,3.0)]*36,[(True,2,3)]*36,[(1,2,3)]*35+[(1,2)]])
def test_invalid_fixed_support(rows):
    with pytest.raises(ValueError):
        m.risk_account(rows)


def source():
    t=date(2020,3,1)
    union=set().union(*m.GROUPS.values())
    a={m.btc.shift(t,-2-i):{k:i for k in union} for i in range(36)}
    a[t]={k:10 for k in union}
    return t,a


def test_excludes_target_and_recent_from_fit():
    t,a=source()
    g=m.GROUPS["tech_VW"]
    before=m.target_account(a,t,g)
    a[m.btc.shift(t,-1)]={k:999999 for k in a[t]}
    a[t]={k:999999 for k in a[t]}
    after=m.target_account(a,t,g)
    assert before["variance"]==after["variance"]
    assert before["mean"]==after["mean"]
    assert before["current_squared_centered_bp2"]!=after["current_squared_centered_bp2"]
    assert after["beyond_two_prior_sd"]


def test_prior_gap_not_compressed():
    t,a=source()
    del a[m.btc.shift(t,-10)]
    a[m.btc.shift(t,-38)]=a[t]
    assert m.target_account(a,t,m.GROUPS["tech_VW"]) is None


def test_target_missing():
    t,a=source()
    del a[t]
    assert m.target_account(a,t,m.GROUPS["tech_VW"]) is None


def test_custom_group_rejected():
    t,a=source()
    with pytest.raises(ValueError):
        m.target_account(a,t,("BTC",))


def test_summary_empty_not_zero():
    assert m.summary([],False)=={"n":0,"mean_variance_bp2":None}


def test_summary_zero_variance_no_ratio():
    a=m.risk_account([(7,7,7)]*36)
    a.update(current_squared_centered_bp2=Fraction(0),beyond_two_prior_sd=False)
    r=m.summary([a],False)
    assert r["zero_variance_count"]==1
    assert r["mean_relative_variance_reduction_fraction"] is None


def test_exact_fixed_contrast():
    a=[{"variance":Fraction(1)},{"variance":Fraction(3)}]
    b=[{"variance":Fraction(2)},{"variance":Fraction(1)}]
    r=m.contrast(a,b)
    assert r["second_minus_first_prior_variance_positive"]==r["second_minus_first_prior_variance_negative"]==1
    assert r["mean_second_minus_first_prior_variance_bp2"]==[-1,2]


def test_unequal_contrast_rejected():
    with pytest.raises(ValueError):
        m.contrast([], [{"variance":1}])


def test_fixed_window_only():
    with pytest.raises(ValueError):
        m.window({},date(2021,1,1),date(2022,12,1))


def test_common_support():
    t,a=source()
    r=m.window(a,*m.btc.WINDOWS[1])
    assert r["all_groups_common"]==1
    assert all(g["n"]==1 for g in r["groups"].values())
    assert all(g["n"]==1 for g in r["fixed_contrasts"].values())
