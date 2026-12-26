"""Generated fixed-lag, support, and exact TIC decomposition contracts."""
from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.research import tic_prior_context as m


@pytest.mark.parametrize(("month","n","expected"),[("2024-01",-1,"2023-12"),("2024-01",-13,"2022-12"),
    ("2024-02",0,"2024-02"),("2024-12",1,"2025-01")])
def test_month_shift(month,n,expected):
    assert m.shift(month,n)==expected


def series():
    f="2024-04"
    index={m.shift(f,-i):Fraction(100) for i in range(1,13)}
    index[f]=Fraction(101)
    return index,{f:Fraction(-1)}


@pytest.mark.parametrize(("value","slope","state"),[(101,-1,"above|negative"),(99,1,"below|positive"),(100,0,"equal|flat")])
def test_fixed_state(value,slope,state):
    index,curve=series()
    index["2024-04"]=Fraction(value)
    curve["2024-04"]=Fraction(slope)
    assert m.regime("2024-06",2,index,curve)==state


def test_future_feature_invariance():
    index,curve=series()
    baseline=m.regime("2024-06",2,index,curve)
    index.update({"2024-05":Fraction(999999),"2024-06":Fraction(-999999)})
    curve["2024-06"]=Fraction(999999)
    assert m.regime("2024-06",2,index,curve)==baseline


def test_feature_excluded_from_median():
    index,curve=series()
    index={k:Fraction(i) for i,k in enumerate(index)}
    index["2024-04"]=Fraction(11,2)
    assert m.regime("2024-06",2,index,curve)=="equal|negative"


def test_no_missing_history_fill():
    index,curve=series()
    del index["2023-04"]
    assert m.regime("2024-06",2,index,curve) is None


@pytest.mark.parametrize("bad",[0,4,True,2.0])
def test_lag_strict(bad):
    with pytest.raises(ValueError):
        m.regime("2024-06",bad,{},{})


def test_minimum_days_and_native_fraction():
    dates=[date(2024,1,1)+timedelta(days=i) for i in range(20)]
    index={d:(100 if i<15 else None) for i,d in enumerate(dates)}
    nominal={d:{"2 Yr":Fraction(3),"10 Yr":Fraction(2)} for d in dates[:15]}
    im,tm=m.monthly(index,nominal)
    assert im["2024-01"]==100 and tm["2024-01"]==-1
    index[dates[0]]=None
    nominal.pop(dates[0])
    assert m.monthly(index,nominal)==({},{})


def test_native_same_day_curve_pairs():
    d=date(2024,1,1)
    assert m.monthly({}, {d:{"2 Yr":3},d+timedelta(days=1):{"10 Yr":4}})==({},{})


def test_exact_decomposition():
    panel={"2024-01":(3,None,None,None,None,None,None),"2024-02":(5,1,None,None,-1,None,None)}
    o=m.outcome(panel,"2024-02","2024-01")
    assert o==(Fraction(2_000_000,3),Fraction(1_000_000,3),Fraction(-1_000_000,3),Fraction(2_000_000,3))
    assert o[0]==sum(o[1:])


@pytest.mark.parametrize("previous",[None,0])
def test_missing_nonpositive_denominator(previous):
    p={"2024-01":(previous,None,None,None,None,None,None),"2024-02":(5,1,None,None,-1,None,None)}
    assert m.outcome(p,"2024-02","2024-01") is None


def test_window_boundary_and_missing_flow():
    p={"2024-01":(3,None,None,None,None,None,None),"2024-02":(5,None,None,None,-1,None,None)}
    assert m.outcome(p,"2024-02","2024-01") is None
    p["2024-02"]=(5,1,None,None,-1,None,None)
    assert m.outcome(p,"2024-02","2024-02") is None


def test_empty_summary_not_zero():
    assert m.summary([])=={"n":0,"mean_ppm":None,"median_ppm":None,"mean_abs_ppm":None}


def test_exact_aggregate_even_median():
    o=[tuple(Fraction(i) for i in (1,2,3,-4)),tuple(Fraction(i) for i in (2,3,4,-5))]
    assert m.summary(o)["median_ppm"]["stock_change"]==[3,2]


def test_fixed_windows_only():
    with pytest.raises(ValueError):
        m.window({},"2023-03","2024-12",{},{})


def test_lag_comparison_same_support_and_sparse_flags():
    panel={k:(100,1,80,1,1,20,0) for k in ["2023-02","2023-03","2023-04"]}
    index={m.shift("2023-02",-i):Fraction(100) for i in range(1,15)}
    index.update({"2023-02":Fraction(100),"2023-03":Fraction(100)})
    curve={k:Fraction(1) for k in index}
    result=m.window(panel,*m.WINDOWS[0],index,curve)
    assert result["eligible_adjacent_outcomes"]==2
    assert result["common_all_lag_outcomes"]==2
    for lag in m.LAGS:
        group=result["fixed_partitions"][str(lag)]
        assert sum(x["n"] for x in group.values())==2
        assert not any(x["descriptive_support_at_least_six"] for x in group.values())
