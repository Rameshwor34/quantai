"""Generated deterministic outage stress, prior chronology and exact tail tests."""
from datetime import date
from fractions import Fraction

import pytest

from quantai.research import btc_tail_missingness as m


def fixture():
    t=date(2024,1,1)
    axis=m.prior_axis(t)
    rows={d:{"BTC":i-18,**{f"{c}_VW":i-18 for c in m.prior.TECH}} for i,d in enumerate(axis)}
    rows[t]={"BTC":-16,**{f"{c}_VW":0 for c in m.prior.TECH}}
    return t,rows,axis


def test_fixed_nearest_rank_and_lowest_average():
    assert m.tail(list(range(36)))==(3,Fraction(3,2),4)
    assert m.tail(list(range(33)))==(3,Fraction(3,2),4)


@pytest.mark.parametrize("bad",[list(range(35)),[0]*35+[True],[0.0]*36])
def test_invalid_tail_support(bad):
    with pytest.raises(ValueError):
        m.tail(bad)


def test_prior_axis_exact_excludes_current_and_recent():
    t,_,axis=fixture()
    assert len(axis)==36
    assert axis[-1]==m.btc.shift(t,-2)
    assert axis[0]==m.btc.shift(t,-37)
    assert t not in axis and m.btc.shift(t,-1) not in axis


def test_recent_outage_fixed():
    _,r,a=fixture()
    assert m.deleted(r,a,"recent_calendar_outage")==set(a[-3:])


def test_adversarial_worst_fixed():
    _,r,a=fixture()
    assert m.deleted(r,a,"worst_BTC_adversarial_outage")==set(a[:3])


def test_tech_stress_tie_earliest_date():
    _,r,a=fixture()
    for d in a:
        r[d].update({f"{c}_VW":0 for c in m.prior.TECH})
    assert m.deleted(r,a,"high_abs_tech_VW_outage")==set(a[:3])


def test_tech_loss_uses_tech_not_btc_return_rank():
    _,r,a=fixture()
    for d in a[-3:]:
        r[d].update({f"{c}_VW":999 for c in m.prior.TECH})
    assert m.deleted(r,a,"high_abs_tech_VW_outage")==set(a[-3:])
    assert m.deleted(r,a,"worst_BTC_adversarial_outage")==set(a[:3])


def test_unknown_scenario_rejected():
    _,r,a=fixture()
    with pytest.raises(ValueError):
        m.deleted(r,a,"random")


def test_actual_gap_withholds_full_not_zero():
    t,r,a=fixture()
    del r[a[0]]
    assert m.observation(r,t) is None


def test_missing_target_withholds():
    t,r,_=fixture()
    del r[t]
    assert m.observation(r,t) is None


def test_future_target_and_recent_cannot_change_prior_tail():
    t,r,_=fixture()
    a=m.observation(r,t)
    r[t]["BTC"]=10000
    r[m.btc.shift(t,-1)]={"BTC":-10000,**{f"{c}_VW":9999 for c in m.prior.TECH}}
    b=m.observation(r,t)
    assert a["full"]["threshold"]==b["full"]["threshold"]
    for s in m.SCENARIOS:
        for k in m.METHODS:
            assert a["scenarios"][s][k]["threshold"]==b["scenarios"][s][k]["threshold"]


def test_worst_deletion_less_severe_threshold():
    t,r,_=fixture()
    a=m.observation(r,t)
    assert a["full"]["threshold"]==-15
    assert a["scenarios"]["worst_BTC_adversarial_outage"]["available_only"]["threshold"]==-12
    assert a["scenarios"]["worst_BTC_adversarial_outage"]["strict_fail_closed_withheld"]


def test_breach_strict_and_tie():
    v=m.outcome(-5,-5,Fraction(-8))
    assert not v["breach"] and v["equal"] and v["downside_gap"]==0
    assert m.outcome(-9,-5,Fraction(-8))["downside_gap"]==4


def test_same_support_summary():
    t,r,_=fixture()
    a=m.observation(r,t)
    s=m.summary([a])
    assert s["n"]==1 and s["full"]["breach_count"]==1
    for k in m.SCENARIOS:
        assert s["scenarios"][k]["strict_fail_closed_withheld"]==1
    z=s["scenarios"]["worst_BTC_adversarial_outage"]["available_only"]
    assert z["threshold_up_same_down"]==[1,0,0]
    assert z["mean_threshold_difference_bp"]==[3,1]


def test_empty_no_fake_zero_tail():
    assert m.summary([])=={"n":0,"scenarios":None}


def test_year_delete_calendar_support():
    t,r,_=fixture()
    a=m.observation(r,t)
    rows={date(y,k,1):a for y in (2020,2021,2022) for k in range(1,13)}
    z=m.year_delete(rows)
    assert len(z["blocks"])==3 and all(b["remaining_n"]==24 for b in z["blocks"])
    assert z["ranges_not_confidence_intervals"]["worst_BTC_adversarial_outage|available_only"]["positive"]==3


def test_sparse_year_delete_withholds():
    t,r,_=fixture()
    a=m.observation(r,t)
    assert m.year_delete({t:a})["ranges_not_confidence_intervals"]["recent_calendar_outage|available_only"] is None


def test_fixed_windows_only():
    with pytest.raises(ValueError):
        m.window({},date(2020,2,1),date(2022,12,1))
