import numpy as np
import pandas as pd
import pytest

from quantai.mine.h4 import _forecasts
from quantai.mine.h4_robustness import (
    admit_monthly,
    audited_daily_monthly,
    compare_family,
    expanding_models,
    period_metrics,
)


def monthly_fixture():
    rng=np.random.default_rng(21)
    months=pd.date_range("2010-01-01",periods=48,freq="MS")
    price=100*np.exp(np.cumsum(rng.normal(0,.1,48)))
    difficulty=10*np.exp(np.cumsum(rng.normal(.04,.05,48)))
    frame=pd.DataFrame({"month":months,"price":price,"difficulty":difficulty,
                        "n_days":months.days_in_month})
    frame["ret_price"]=frame.price.pct_change()
    return frame


def test_complete_months_and_price_return_admission():
    x=monthly_fixture()
    assert len(admit_monthly(x))==48
    for broken in (x.iloc[::-1],x.drop(index=10),x.assign(n_days=30),x.assign(ret_price=0.)):
        with pytest.raises(ValueError):
            admit_monthly(broken)
    with pytest.raises(ValueError):
        admit_monthly(x.assign(price=-1.))


def test_daily_cutoff_applied_before_complete_months_and_gap_failure():
    dates=pd.date_range("2020-01-15","2020-04-20",freq="D")
    d=pd.DataFrame({"date":dates,"price":np.arange(len(dates))+1.,"difficulty":100.,"blocks":10.})
    monthly,audit=audited_daily_monthly(d)
    assert monthly.month.dt.month.tolist()==[2,3]
    assert [row["observed_days"] for row in audit["excluded_boundary_months"]]==[17,20]
    truncated,cut=audited_daily_monthly(d,cutoff="2020-03-15")
    assert truncated.month.dt.month.tolist()==[2]
    assert cut["excluded_boundary_months"][-1]["observed_days"]==15
    with pytest.raises(ValueError,match="incomplete interior"):
        audited_daily_monthly(d[d.date!=pd.Timestamp("2020-02-05")])


def test_expanding_price_regression_matches_registered_model_on_admitted_months():
    x=monthly_fixture()
    out=expanding_models(x,start=24)
    old=_forecasts(x,start=24)
    np.testing.assert_allclose(out.lagged_price,old.forecast_price)
    np.testing.assert_allclose(out.drift,old.forecast_trend)
    assert (out.train_end.to_numpy()<out.index.to_numpy()).all()
    assert out.n_train.iloc[0]==22
    assert len(out)==24


def test_no_leakage_or_censoring_future_changes():
    x=monthly_fixture()
    a=expanding_models(x,start=24)
    changed=x.copy()
    changed.loc[24:,"price"]*=5.
    changed.loc[24:,"difficulty"]*=2.
    changed["ret_price"]=changed.price.pct_change()
    b=expanding_models(changed,start=24)
    np.testing.assert_allclose(a.iloc[0][["naive","drift","lagged_price","ar1"]].to_numpy(dtype=float),
                               b.iloc[0][["naive","drift","lagged_price","ar1"]].to_numpy(dtype=float))
    assert a.actual.iloc[0]!=b.actual.iloc[0]
    prefix=expanding_models(x.iloc[:35],start=24)
    pd.testing.assert_frame_equal(prefix,a.iloc[:11])


def test_family_all_pairs_multiplicity_and_constant_ties():
    f=expanding_models(monthly_fixture(),start=24)
    rows=compare_family(f)
    assert len(rows)==12
    assert all(r["dm_holm"]["family_size"]==12 for r in rows)
    assert all(r["dm_holm"]["adjusted_p"]>=r["dm_p_value"] for r in rows)
    assert all([s["block_len"] for s in r["block_sensitivity"]]==[3,6,12] for r in rows)
    tied=f.assign(naive=0.,drift=0.,lagged_price=0.,ar1=0.)
    for r in compare_family(tied):
        assert r["dm_p_value"]==1.
        assert r["dm_holm"]["adjusted_p"]==1.
    assert sum(row["n"] for row in period_metrics(f))==len(f)
