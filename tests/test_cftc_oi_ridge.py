from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.data import cftc_oi_ridge as m
from quantai.data import cftc_position_source as b


def row(d,oi=100,code="133741"):
    return b.Row(d,code,"TEST",("CME","00","133"),"CONTRACT",oi,
                 {"leveraged_money":(20,10,0),"asset_manager":(15,20,0)},(0,0,0,0),0)


def panel():
    d=date(2024,2,6)
    values=[120,100,80,40,20,10]
    return d,{d-timedelta(days=7*i):row(d-timedelta(days=7*i),v)
              for i,v in enumerate(values)}


def test_proxy_features_ignore_target_and_unavailable_week():
    d,p=panel()
    kind,e=m.example(p,d)
    assert kind=="supported"
    assert e.y==20*m.SCALE
    assert e.persistence==100*m.SCALE
    assert e.rolling==100*m.SCALE
    assert e.x[:3]==(100000,100000,100000)
    p[d]=replace(p[d],oi=130)
    old=d-timedelta(days=7)
    p[old]=replace(p[old],oi=90)
    e2=m.example(p,d)[1]
    assert e2.x==e.x and e2.persistence==e.persistence and e2.rolling==e.rolling
    assert e2.y!=e.y


@pytest.mark.parametrize("problem",["missing","unit","identity","quarantine","code"])
def test_chain_rejects(problem):
    d,p=panel()
    old=d-timedelta(days=28)
    if problem=="missing":
        del p[old]
        assert m.example(p,d)[0]=="missing_exact_week_chain"
    else:
        opts={"unit":{"units":"OTHER"},"identity":{"identity":("X","00","133")},
              "quarantine":{"errors":(1,0,0,0)},"code":{"code":"099741"}}
        p[old]=replace(p[old],**opts[problem])
        assert m.example(p,d)[0]=="noncomparable_or_unreconciled_chain"


@pytest.mark.parametrize("day",[date(2026,12,14),date(2026,12,16),date(2026,12,22),date(2024,1,1)])
def test_nonweekly_excludes(day):
    assert m.example({},day)==("not_registered_weekly_label",None)


def fixtures(n=50,year=2020):
    return [m.Example(date(year,1,1)+timedelta(days=i), "133741", 20000, (0,0,0,0,0),0,0)
            for i in range(n)]


def test_exact_ridge_intercept_and_suppression():
    assert m.fit(fixtures(39)) is None
    beta=m.fit(fixtures())
    assert beta==(Fraction(1,5),Fraction(0),Fraction(0),Fraction(0),Fraction(0),Fraction(0))
    assert m.predict(fixtures()[0],beta)==20000


def test_fit_rejects_holdout():
    rows=fixtures()
    rows[-1]=replace(rows[-1],day=date(2023,1,1))
    with pytest.raises(ValueError):
        m.fit(rows)


@pytest.mark.parametrize("kind",["duplicate","mixed"])
def test_fit_rejects_duplicate_mixed(kind):
    rows=fixtures()
    if kind=="duplicate":
        rows[-1]=rows[0]
    else:
        rows[-1]=replace(rows[-1],code="099741")
    with pytest.raises(ValueError):
        m.fit(rows)


def test_nonzero_ridge_penalty_analytic():
    # +/-1 scaled feature, y +/-10 percentage points, symmetric fit.
    rows=[replace(e,x=(m.X_SCALE if i%2==0 else -m.X_SCALE,0,0,0,0),
                  y=10*m.SCALE if i%2==0 else -10*m.SCALE)
          for i,e in enumerate(fixtures())]
    beta=m.fit(rows)
    assert beta[0]==0 and beta[1]==Fraction(1,2)
    assert m.predict(rows[0],beta)==5*m.SCALE


def test_eval_paired_and_uncertainty():
    beta=m.fit(fixtures())
    e=[replace(r,day=date(2024,1,1)+timedelta(days=i*3)) for i,r in enumerate(fixtures())]
    assert m.evaluate(e[:19],beta)["suppressed"]
    result=m.evaluate(e,beta)
    assert result["mae_ticks"]["ridge"]==0
    assert result["ridge_minus_baseline_absolute_error_total_ticks"]["zero"]==-1000000
    assert result["calendar_quarters"]==2
    assert result["leave_one_calendar_quarter_out_paired_mae_delta_ticks_range"]["zero"] is None


def test_validation_and_holdout_immutable():
    # Evaluate two changed holdouts; training only depends on earlier fixtures.
    train=fixtures()
    beta=m.fit(train)
    eval_rows=[replace(r,day=date(2024,1,1)+timedelta(days=i)) for i,r in enumerate(train)]
    transformed=[replace(r,y=0) for r in eval_rows]
    assert m.evaluate(eval_rows,beta)["mae_ticks"]["ridge"]==0
    assert m.evaluate(transformed,beta)["mae_ticks"]["ridge"]==20000
    assert m.fit(train)==beta


def test_actual_input_missing(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(tmp_path,tmp_path)



def test_unseen_later_identity_never_enters_evaluation():
    train=[date(2020,1,7)+timedelta(days=7*i) for i in range(48)]
    test=[date(2024,1,2)+timedelta(days=7*i) for i in range(32)]
    axes={y:() for y in m.YEARS}
    axes[2020]=tuple(train)
    axes[2024]=tuple(test)
    rows=[row(d,100+i,c) for c in m.CODES for i,d in enumerate(train)]
    rows.extend(replace(row(d,100+i,c),identity=("CME","00","180")) if c=="133742" else row(d,100+i,c)
                for c in m.CODES for i,d in enumerate(test))
    result=m.study(rows,axes)
    assert result["coverage"]["133742"]["2024"]=={"unseen_training_identity":32}
    assert result["frozen_holdout"]["2024"]["all_four_common_targets"]==0
    assert result["frozen_holdout"]["2024"]["core_three_common_targets"]==27


def test_ambiguous_training_identity_rejected():
    axes={y:() for y in m.YEARS}
    d=date(2020,1,7)
    rows=[row(d,100,c) for c in m.CODES]
    rows.append(replace(row(d+timedelta(days=7),100,"133741"),identity=("CME","00","180")))
    with pytest.raises(ValueError,match="ambiguous training"):
        m.study(rows,axes)
