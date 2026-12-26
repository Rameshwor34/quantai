"""Synthetic algebra, admission and clock controls for monthly cross quotes."""
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction as F

import pytest

from quantai.data.ecb_reference_fx import Archive, ReferenceRow
from quantai.research import ecb_monthly_cross_aggregation as m

MONTH=date(2024,1,1)


def rows(last=date(2024,1,24)):
    ds=[MONTH+timedelta(days=i) for i in range((last-MONTH).days+1) if (MONTH+timedelta(days=i)).weekday()<5]
    return tuple(ReferenceRow(d,{"EUR":F(1),"USD":F(1+i%2),"JPY":F(3+i%3)}) for i,d in enumerate(ds))


def history(rs,capture=datetime(2024,3,1,tzinfo=UTC)):
    return Archive(rs,capture,"a","b","c",1,1)


def test_exact_cross_not_ratio_of_means():
    r=rows()
    a,b,c,d=m.month_stats(r,"JPY",MONTH)["admitted"]
    assert a==m.mean([v.rates["JPY"]/v.rates["USD"] for v in r])
    assert a!=b
    assert c>d
    assert a*c>1


def test_constant_legs_equality():
    r=tuple(ReferenceRow(v.day,{"EUR":F(1),"USD":F(2),"JPY":F(4)}) for v in rows())
    assert m.month_stats(r,"JPY",MONTH)["admitted"]==(F(2),F(2),F(1,2),F(1,2))


@pytest.mark.parametrize("key",["USD","JPY"])
def test_missing_leg_withholds_month(key):
    r=list(rows())
    r[0]=ReferenceRow(r[0].day,{**r[0].rates,key:None})
    result=m.month_stats(tuple(r),"JPY",MONTH)
    assert "admitted" not in result
    assert result["common"]==len(r)-1


def test_small_month_withheld():
    assert "admitted" not in m.month_stats(rows()[:14],"JPY",MONTH)


@pytest.mark.parametrize("variant",["reverse","duplicate","wrong_month","wrong_eur"])
def test_bad_axis_or_identity(variant):
    r=rows()
    if variant=="reverse":
        r=r[::-1]
    elif variant=="duplicate":
        r=(r[0],*r)
    elif variant=="wrong_month":
        r=(*r,ReferenceRow(date(2024,2,1),r[-1].rates))
    else:
        r=(ReferenceRow(r[0].day,{**r[0].rates,"EUR":F(2)}),*r[1:])
    with pytest.raises(ValueError):
        m.month_stats(r,"JPY",MONTH)


@pytest.mark.parametrize("xs",[[],[F(0)],[F(-1)],[1]])
def test_invalid_mean(xs):
    with pytest.raises(ValueError):
        m.mean(xs)


def test_lag_clock():
    r=rows(date(2024,1,31))
    assert m.available(r,MONTH,history(r),2)
    assert not m.available(r,MONTH,history(r),7)
    assert m.available(r[:-2],MONTH,history(r),7)


def test_capture_excludes_incomplete():
    r=rows()
    assert m.groups(history(r,datetime(2024,1,28,tzinfo=UTC)))=={}
    assert m.groups(history(r))[MONTH]==r


def test_capture_rejects_future():
    with pytest.raises(ValueError):
        m.groups(history(rows(),datetime(2024,1,10,tzinfo=UTC)))


def test_nonadjacent_skipped():
    r=rows()
    march=tuple(ReferenceRow(date(2024,3,x.day.day),x.rates) for x in r)
    h=history(r+march,datetime(2024,4,1,tzinfo=UTC))
    result=m.window(m.groups(h),h,"JPY",MONTH,date(2024,3,1))
    assert result["directions"]["nonadjacent_skipped"]==1
    assert result["directions"]["adjacent_full_support"]==0
    assert result["actual_historical_as_issued_months"]==0


def test_rounding_does_not_drive_sign():
    assert m.ppm(F(1,10_000_000))==0
    assert m.sign(F(1,10_000_000))==1
    assert m.sign(F(0))==0
