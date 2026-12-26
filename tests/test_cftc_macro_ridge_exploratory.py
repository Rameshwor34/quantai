from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data import cftc_oi_ridge as ridge
from quantai.research.cftc_macro_ridge_exploratory import (
    Extended,
    SlopeContext,
    evaluate,
    fit_macro,
    predict_macro,
    vector,
)


def q(lo="1", hi="2"):
    return {"2 Yr": Decimal(lo) if lo is not None else None,
            "10 Yr": Decimal(hi) if hi is not None else None}


def dt(d, h=0):
    return datetime(d.year,d.month,d.day,h,tzinfo=UTC)


def sample(start=date(2021,1,1), n=40, slope=0, code="A"):
    return [Extended(ridge.Example(start+timedelta(days=7*i),code,1000*i,
                                   (i,2*i,3*i,4*i,5*i),0,0),slope) for i in range(n)]


def test_strict_clock_equal_is_ineligible():
    a,b,c=date(2024,1,2),date(2024,1,3),date(2024,1,8)
    ctx=SlopeContext({a:q("1","2"), b:q("1","3"), c:q()})
    # Jan 3 + two local days = Jan 5 05 UTC. Equality cannot use that quote.
    assert ctx.lookup(dt(date(2024,1,5),5)) == ("supported",1000)
    assert ctx.lookup(dt(date(2024,1,5),6)) == ("supported",2000)


def test_dst_clock():
    a,b,c=date(2024,3,8),date(2024,3,9),date(2024,3,15)
    ctx=SlopeContext({a:q("1","2"),b:q("1","3"),c:q()})
    assert ctx.lookup(dt(date(2024,3,11),4)) == ("supported",1000)
    assert ctx.lookup(dt(date(2024,3,11),5)) == ("supported",2000)


def test_no_previous_complete_fallback():
    ctx=SlopeContext({date(2024,1,1):q(),date(2024,1,2):q(None),date(2024,1,9):q()})
    assert ctx.lookup(dt(date(2024,1,5))) == ("missing_selected_tenor",None)


def test_stale_and_outside_support():
    ctx=SlopeContext({date(2024,1,1):q(),date(2024,2,1):q()})
    assert ctx.lookup(dt(date(2024,1,20))) == ("stale_latest_quote",None)
    assert ctx.lookup(dt(date(2024,2,10))) == ("outside_nominal_archive",None)


def test_before_first_quote():
    assert SlopeContext({date(2024,1,2):q()}).lookup(dt(date(2024,1,2))) == ("no_prior_quote",None)


def test_non_utc_issue_rejected():
    ctx=SlopeContext({date(2024,1,2):q()})
    with pytest.raises(ValueError):
        ctx.lookup(datetime(2024,1,5))


@pytest.mark.parametrize("lo,hi,expect", [("3","2",-1000),("2.01","2.02",10),("3","3",0)])
def test_slope_units(lo,hi,expect):
    ctx=SlopeContext({date(2024,1,2):q(lo,hi),date(2024,1,8):q()})
    assert ctx.lookup(dt(date(2024,1,6))) == ("supported",expect)


def test_nonfinite_quote_rejected():
    ctx=SlopeContext({date(2024,1,2):q("NaN","2"),date(2024,1,8):q()})
    with pytest.raises(ValueError):
        ctx.lookup(dt(date(2024,1,6)))


def test_zero_macro_exactly_matches_original_ridge():
    train=sample()
    b=ridge.fit([e.original for e in train])
    m=fit_macro(train)
    assert b is not None and m is not None
    assert m == (*b,Fraction(0))
    assert predict_macro(train[-1],m) == ridge.predict(train[-1].original,b)


def test_constant_macro_absorbed_by_free_intercept():
    train=sample(slope=500)
    b=ridge.fit([e.original for e in train])
    m=fit_macro(train)
    assert b is not None and m is not None and m[-1] == 0
    assert predict_macro(train[-1],m) == ridge.predict(train[-1].original,b)


def test_train_minimum_and_no_test_fitting():
    assert fit_macro(sample(n=39)) is None
    with pytest.raises(ValueError):
        fit_macro(sample(start=date(2024,1,1)))


def test_duplicate_training_days_rejected():
    train=sample()
    train[-1]=train[0]
    with pytest.raises(ValueError):
        fit_macro(train)


def test_mixed_training_codes_rejected():
    train=sample()
    train[-1]=sample(start=date(2021,12,30),n=1,code="B")[0]
    with pytest.raises(ValueError):
        fit_macro(train)


def test_macro_vector_and_bad_arity():
    e=sample(n=1)[0]
    assert vector(e)==(ridge.X_SCALE,*e.original.x,e.slope)
    with pytest.raises(ValueError):
        predict_macro(e,(Fraction(0),))


def test_paired_eval_equal_models_and_suppression():
    train=sample()
    b=ridge.fit([e.original for e in train])
    m=fit_macro(train)
    items=sample(start=date(2024,1,1),n=24)
    a=evaluate(items,b,m)
    assert a["macro_minus_comparator_error_total_ticks"]["no_macro_ridge"]==0
    assert a["macro_win_tie_loss_vs_no_macro"]==[0,24,0]
    assert evaluate(items[:19],b,m)=={"targets":19,"suppressed":True}


def test_duplicate_eval_rejected():
    train=sample()
    b=ridge.fit([e.original for e in train])
    m=fit_macro(train)
    items=sample(n=24)
    items[-1]=items[0]
    with pytest.raises(ValueError):
        evaluate(items,b,m)
