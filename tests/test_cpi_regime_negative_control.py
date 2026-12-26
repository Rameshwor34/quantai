"""Generated chronology, exact medians, common support and baseline controls."""
from datetime import date
from fractions import Fraction

import pytest

from quantai.research import cpi_regime_negative_control as m


def fixture():
    t=date(2024,1,1)
    rows={}
    cpi={}
    for i in range(36):
        k=m.bls.shift(t,-2-i)
        y={"SA":i,"NSA":-i}
        cpi[k]=y
        rows[k]={"y":y,"current_regime":"positive" if i<18 else "negative",
                 "older_regime":"negative" if i<18 else "positive"}
    cpi[t]={"SA":10,"NSA":-10}
    rows[t]={"y":cpi[t],"current_regime":"positive","older_regime":"positive"}
    return t,rows,cpi


def test_fractional_median_exact():
    assert m.fixed_median([1,2])==Fraction(3,2)
    assert m.fixed_median([-3,1,9])==1


@pytest.mark.parametrize("bad",[[],[True],[1.2]])
def test_invalid_median(bad):
    with pytest.raises(ValueError):
        m.fixed_median(bad)


def test_fixed_chronology():
    t,rows,cpi=fixture()
    r,s=m.estimate(rows,cpi,t)
    assert s=="admitted" and r["training_n"]==36
    assert r["same_regime_n"]==r["older_regime_n"]==18
    assert r["targets"]["SA"]["absolute"]["unconditional_median"]==Fraction(15,2)
    assert r["targets"]["SA"]["absolute"]["energy_conditioned_median"]==Fraction(3,2)
    assert r["targets"]["SA"]["absolute"]["older_12m_conditioned_median"]==Fraction(33,2)


def test_target_and_recent_not_fit():
    t,rows,cpi=fixture()
    a=m.prior_records(rows,t)
    rows[t]["y"]={"SA":99999,"NSA":99999}
    rows[m.bls.shift(t,-1)]={"y":{"SA":99999,"NSA":99999},"current_regime":"positive","older_regime":"positive"}
    assert m.prior_records(rows,t)==a


def test_training_gap_not_backfilled_outside_window():
    t,rows,cpi=fixture()
    for i in range(13):
        del rows[m.bls.shift(t,-3-i)]
    rows[m.bls.shift(t,-38)]=rows[t]
    assert m.estimate(rows,cpi,t)==(None,"insufficient_fixed_calendar_training")


def test_sparse_regime_no_unconditional_fallback():
    t,rows,cpi=fixture()
    rows[t]["older_regime"]="zero"
    assert m.estimate(rows,cpi,t)==(None,"sparse_regime_or_placebo_training")


def test_missing_target_separate():
    t,rows,cpi=fixture()
    del cpi[t]
    assert m.estimate(rows,cpi,t)==(None,"target_cpi_missing")


def test_missing_commodity_target():
    t,rows,cpi=fixture()
    del rows[t]
    assert m.estimate(rows,cpi,t)==(None,"target_commodity_current_or_placebo_unavailable")


def test_last_known_missing_not_filled():
    t,rows,cpi=fixture()
    del cpi[m.bls.shift(t,-2)]
    assert m.estimate(rows,cpi,t)==(None,"last_known_cpi_missing")


def test_last_known_t_minus_2_not_previous_month():
    t,rows,cpi=fixture()
    a=m.estimate(rows,cpi,t)[0]
    cpi[m.bls.shift(t,-1)]={"SA":1000,"NSA":1000}
    assert m.estimate(rows,cpi,t)[0]==a


def test_future_target_outcome_changes_error_not_prior_median():
    t,rows,cpi=fixture()
    a=m.estimate(rows,cpi,t)[0]
    cpi[t]={"SA":50,"NSA":-50}
    rows[t]["y"]=cpi[t]
    b=m.estimate(rows,cpi,t)[0]
    assert a["training_n"]==b["training_n"]
    for key in m.METHODS:
        assert b["targets"]["SA"]["signed"][key]-a["targets"]["SA"]["signed"][key]==40


def test_exact_pairwise_differences():
    t,r,c=fixture()
    x,_=m.estimate(r,c,t)
    s=m.stats([x],"SA")["methods"]
    assert s["energy_conditioned_median"]["paired_MAE_difference_vs_unconditional_bp"]==[-6,1]
    assert s["energy_conditioned_median"]["wins_ties_losses_vs_unconditional"]==[1,0,0]
    assert s["older_12m_conditioned_median"]["wins_ties_losses_vs_unconditional"]==[0,0,1]


def test_empty_withholds_stats():
    assert m.stats([],"SA")=={"n":0,"methods":None}


def test_year_block_minimum_and_no_intervals():
    t,r,c=fixture()
    x,_=m.estimate(r,c,t)
    rows={date(y,k,1):x for y in (2023,2024) for k in range(1,13)}
    a=m.delete_year(rows)
    assert len(a["blocks"])==2
    assert all(v["remaining_n"]==12 for v in a["blocks"])
    assert a["ranges_not_intervals"]["SA|energy_conditioned_median"]["negative"]==2


def test_sparse_year_block_range_withheld():
    t,r,c=fixture()
    x,_=m.estimate(r,c,t)
    a=m.delete_year({date(2023,1,1):x})
    assert a["ranges_not_intervals"]["SA|energy_conditioned_median"] is None


def test_fixed_held_windows_only():
    with pytest.raises(ValueError):
        m.window({}, {},date(2023,2,1),date(2024,12,1))


def test_all_models_shared_support():
    _,r,c=fixture()
    a=m.window(r,c,*m.WINDOWS[0])
    n=a["all_models_common"]
    assert n==12
    for target in m.TARGETS:
        assert a["benchmarks"][target]["n"]==n
        assert set(a["benchmarks"][target]["methods"])==set(m.METHODS)
