import numpy as np
import pandas as pd
import pytest

from quantai.mine.h4_nested_inference import (
    clark_west_adjusted,
    nested_expanding_forecasts,
    nested_family,
    synthetic_calibration,
    synthetic_monthly_control,
)
from quantai.mine.h4_robustness import expanding_models


def test_adjusted_loss_formula_and_hac_oracle():
    y=np.arange(8,dtype=float)
    r=np.zeros(8)
    u=np.ones(8)
    raw=y**2-(y-1)**2
    d=raw+1.
    xc=d-d.mean()
    expected=xc@xc/8+2*(1-.5)*(xc[1:]@xc[:-1]/8)
    got=clark_west_adjusted(y,r,u,lag=1)
    assert got["raw_mse_difference"]==pytest.approx(raw.mean())
    assert got["adjustment_mean"]==1.
    assert got["adjusted_mean"]==pytest.approx(d.mean())
    assert got["hac_long_run_variance"]==pytest.approx(expected)
    assert got["cw_statistic"]==pytest.approx(d.mean()/np.sqrt(expected/8))
    assert got["one_sided_p"]<.05


def test_identical_and_constant_differential_handling():
    y=np.ones(10)
    r=np.zeros(10)
    same=clark_west_adjusted(y,r,r,lag=3)
    assert same["status"]=="identical_adjusted_loss" and same["one_sided_p"]==1.
    degenerate=clark_west_adjusted(y,r,np.ones(10),lag=3)
    assert degenerate["status"]=="degenerate_hac" and degenerate["one_sided_p"] is None
    with pytest.raises(ValueError):
        clark_west_adjusted(y,r,r,lag=9)


def test_date_matching_and_causal_nested_expanding_parity():
    x=synthetic_monthly_control(4,"planted")
    f=nested_expanding_forecasts(x)
    g=expanding_models(x)
    pd.testing.assert_index_equal(f.index,g.index)
    for name in ("drift","ar1","lagged_price"):
        np.testing.assert_allclose(f[name],g[name],atol=1e-12)
    assert (f.train_end.to_numpy()<f.index.to_numpy()).all()
    changed=x.copy()
    changed.loc[changed.index[-1],"price"]*=2
    changed.loc[changed.index[-1],"difficulty"]*=1.5
    changed["ret_price"]=changed.price.pct_change(fill_method=None)
    q=nested_expanding_forecasts(changed)
    pd.testing.assert_frame_equal(f.drop(columns="actual"),q.drop(columns="actual"))
    assert f.actual.iloc[-1]!=q.actual.iloc[-1]
    with pytest.raises(ValueError):
        clark_west_adjusted(f.actual,f.drift,f.ar1.iloc[1:],lag=3)


def test_rank_deficient_history_and_holm_fixed_family():
    x=synthetic_monthly_control(2,"null")
    x["price"]=1.
    x["ret_price"]=x.price.pct_change()
    with pytest.raises(ValueError,match="rank-deficient"):
        nested_expanding_forecasts(x)
    f=nested_expanding_forecasts(synthetic_monthly_control(2,"planted"))
    d=nested_family(f)
    assert len(d["comparisons"])==3
    for r in d["comparisons"]:
        assert r["holm"]["family_size"]==3
        assert [q["lag"] for q in r["lag_sensitivity"]]==[0,3,6]
        assert r["primary"]["lag"]==3
        assert r["holm"]["adjusted_p"]>=r["primary"]["one_sided_p"]


def test_fixed_synthetic_null_and_planted_controls():
    a=synthetic_monthly_control(7,"null")
    b=synthetic_monthly_control(7,"planted")
    pd.testing.assert_series_equal(a.price,b.price)
    assert not np.allclose(a.difficulty,b.difficulty)
    result=synthetic_calibration()
    assert len(result["rows"])==2
    assert all(r["seeds"]==24 and r["valid_tests"]==24 for r in result["rows"])
    assert result["rows"][0]["true_incremental_price_coefficient"]==0
    assert result["rows"][1]["true_incremental_price_coefficient"]==.35
    assert result["rows"][1]["raw_rejection_count"]>result["rows"][0]["raw_rejection_count"]
