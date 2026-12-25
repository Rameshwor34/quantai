import numpy as np
import pandas as pd
import pytest

from quantai.mine.h4_intervals import (
    calibration_summary,
    empirical_quantile,
    interval_scores,
    matched_interval_comparison,
    residual_intervals,
)


def forecasts():
    idx=pd.date_range("2020-01-01",periods=12,freq="MS")
    return pd.DataFrame({"actual":np.arange(12,dtype=float),"model":1.,
                         "train_end":idx-pd.offsets.MonthBegin(1)},index=idx)


def test_residual_order_statistic_no_interpolation():
    assert empirical_quantile([3,1,2,4],.25)==1
    assert empirical_quantile([3,1,2,4],.99)==4
    assert empirical_quantile([3,1,2,4],0)==1
    with pytest.raises(ValueError):
        empirical_quantile([], .5)


def test_strict_prior_rolling_and_expanding_intervals():
    f=forecasts()
    a=residual_intervals(f,model="model",nominal=.8,method="signed_equal_tail",
                         mode="rolling",calibration_minimum=4)
    assert a.iloc[0].lower==0.
    assert a.iloc[0].upper==3.
    assert a.iloc[0].calibration_end==f.index[3]
    assert (a.calibration_end.to_numpy()<a.index.to_numpy()).all()
    b=residual_intervals(f,model="model",nominal=.8,method="absolute_symmetric",
                         mode="expanding",calibration_minimum=4)
    assert b.iloc[0].lower==-1.
    assert b.iloc[0].upper==3.
    assert a.n_calibration.tolist()==[4]*8
    assert b.n_calibration.tolist()==list(range(4,12))
    changed=f.copy()
    changed.loc[f.index[4]:,"actual"]*=10.
    c=residual_intervals(changed,model="model",nominal=.8,method="signed_equal_tail",
                         mode="rolling",calibration_minimum=4)
    assert c.iloc[0].lower==a.iloc[0].lower and c.iloc[0].upper==a.iloc[0].upper
    assert c.iloc[0].actual!=a.iloc[0].actual


def test_pinball_interval_score_oracle_and_tail_ties():
    f=pd.DataFrame({"lower":[0.]*4,"upper":[2.]*4,"actual":[-1.,0.,2.,3.]})
    s=interval_scores(f,nominal=.8)
    assert s.interval_score.tolist()==pytest.approx([12.,2.,2.,12.])
    np.testing.assert_allclose(s.interval_score,10*(s.lower_pinball+s.upper_pinball))
    r=calibration_summary(f,nominal=.8)
    assert r["covered_count"]==2
    assert r["below_count"]==r["above_count"]==1
    assert r["lower_ties"]==r["upper_ties"]==1
    with pytest.raises(ValueError):
        interval_scores(f.assign(lower=10.),nominal=.8)


def test_matched_comparisons_zero_and_mismatch():
    f=forecasts()
    a=residual_intervals(f,model="model",nominal=.8,method="signed_equal_tail",
                         mode="rolling",calibration_minimum=4)
    r=matched_interval_comparison(a,a,nominal=.8,block_len=3,draws=20)
    assert all(v==0. for v in r["mean_first_minus_second"].values())
    assert all(v==[0.,0.] for v in r["descriptive_percentile_interval"].values())
    with pytest.raises(ValueError,match="identical"):
        matched_interval_comparison(a,a.iloc[1:],nominal=.8,block_len=3)
    with pytest.raises(ValueError,match="identical"):
        matched_interval_comparison(a,a.assign(actual=a.actual+1),nominal=.8,block_len=3)


def test_invalid_forecast_clock_rejected():
    f=forecasts()
    for bad in (f.iloc[::-1],f.drop(index=f.index[5]),f.assign(train_end=f.index)):
        with pytest.raises(ValueError):
            residual_intervals(bad,model="model",nominal=.8,method="signed_equal_tail",
                               mode="rolling",calibration_minimum=4)
