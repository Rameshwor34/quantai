"""Source-declared close/volume basis and explicit missing liquidity support."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.models import compute_features, cost_inputs, make_long_frame, run_ml_oof


def inputs():
    dates=pd.date_range("2024-01-02",periods=150)
    t=np.arange(len(dates),dtype=float)
    raw=pd.DataFrame({"A":100+t,"B":20+t/2},index=dates)
    adjusted=raw.copy()*2
    v=pd.DataFrame({"A":1000+np.arange(len(dates)),"B":2000+2*np.arange(len(dates))},index=dates,dtype=float)
    return raw,adjusted,v


def strict_kwargs(raw):
    return {"liquidity_basis":"raw_close_share_volume","raw_liquidity_close":raw,"liquidity_currency":"USD"}


def test_raw_close_proxy_independent_of_adjusted_feature_close():
    raw,adj,v=inputs()
    k=strict_kwargs(raw)
    f=compute_features(adj,v,**k)
    _,adv=cost_inputs(adj,v,**k)
    pd.testing.assert_frame_equal(f["adv_z"],compute_features(adj*17,v,**k)["adv_z"])
    pd.testing.assert_frame_equal(adv,cost_inputs(adj*17,v,**k)[1])
    assert f["adv_z"].iloc[:62].isna().all().all()
    assert adv.iloc[:21].isna().all().all()
    assert adv.iloc[21,0]==pytest.approx((raw.A*v.A).iloc[:21].mean())
    assert f["adv_z"].iloc[62,0]==pytest.approx(np.log((raw.A*v.A).iloc[62])-np.log((raw.A*v.A).iloc[:63]).mean())


def test_zero_and_missing_notional_flags_and_full_lookback():
    raw,adj,v=inputs()
    v.iloc[70,0]=0
    v.iloc[71,0]=np.nan
    long=make_long_frame(adj,v,**strict_kwargs(raw))
    a=long[long.ticker.eq("A")].reset_index(drop=True)
    assert a.loc[70,"liquidity_observed"] and not a.loc[70,"liquidity_positive"]
    assert not a.loc[71,"liquidity_observed"]
    assert a.loc[69,"liquidity_feature_support"]
    assert not a.loc[133,"liquidity_feature_support"]
    assert a.loc[134,"liquidity_feature_support"]
    assert a.loc[70,"prior_adv_support"] and not a.loc[71,"prior_adv_support"]
    assert not a.loc[92,"prior_adv_support"]
    assert a.loc[93,"prior_adv_support"]
    # The other instrument's raw window remains observed regardless of A.
    b=long[long.ticker.eq("B")].reset_index(drop=True)
    assert b.loc[71,"liquidity_feature_support"]


def test_strict_unavailable_not_zero_even_before_standardization():
    _,adj,_=inputs()
    legacy=compute_features(adj)
    assert legacy["adv_z"].eq(0).all().all()
    k={"liquidity_basis":"unavailable"}
    assert compute_features(adj,**k)["adv_z"].isna().all().all()
    long=make_long_frame(adj,**k)
    assert long["adv_z"].isna().all() and long["adv"].isna().all()
    assert not long["liquidity_feature_support"].any()
    # Even an unsupported row accidentally overwritten with zero is not
    # admitted to volume-dependent tabular training/scoring.
    long["adv_z"]=0.
    folds=[SimpleNamespace(train=np.arange(100),test=np.arange(100,150),index=0)]
    assert run_ml_oof("ridge",long,folds,feature_cols=["adv_z"],tune=False).predictions.empty
    with pytest.raises(ValueError,match="sequence support"):
        run_ml_oof("lstm",long,folds,close=adj)


def test_strict_requires_exact_raw_volume_axes_and_units():
    raw,adj,v=inputs()
    with pytest.raises(ValueError,match="raw close"):
        compute_features(adj,v,liquidity_basis="raw_close_share_volume",liquidity_currency="USD")
    with pytest.raises(ValueError,match="ordered feature axes"):
        compute_features(adj,v[["B","A"]],**strict_kwargs(raw))
    v.iloc[0,0]=1.5
    with pytest.raises(ValueError,match="whole units"):
        compute_features(adj,v,**strict_kwargs(raw))


def test_strict_feature_and_adv_prefix_invariance():
    raw,adj,v=inputs()
    cut=100
    f=compute_features(adj,v,**strict_kwargs(raw))
    _,a=cost_inputs(adj,v,**strict_kwargs(raw))
    t=compute_features(adj.iloc[:cut],v.iloc[:cut],**strict_kwargs(raw.iloc[:cut]))
    _,b=cost_inputs(adj.iloc[:cut],v.iloc[:cut],**strict_kwargs(raw.iloc[:cut]))
    pd.testing.assert_frame_equal(f["adv_z"].iloc[:cut],t["adv_z"])
    pd.testing.assert_frame_equal(a.iloc[:cut],b)


def test_strict_supported_tabular_fit_abstains_on_unavailable_feature():
    dates=pd.date_range("2024-01-02",periods=260)
    t=np.arange(len(dates),dtype=float)
    raw=pd.DataFrame({"A":100+t,"B":20+t/2,"C":70+t/3},index=dates)
    adjusted=raw*2
    volume=pd.DataFrame({"A":1000+t,"B":2000+2*t,"C":3000+t},index=dates)
    volume.iloc[180,0]=np.nan
    long=make_long_frame(adjusted,volume,**strict_kwargs(raw))
    folds=[SimpleNamespace(train=np.arange(160),test=np.arange(160,260),index=0)]
    # The tabular model uses genuine support rather than replacing a gap
    # with a numeric zero. A and its following incomplete windows abstain.
    result=run_ml_oof("ridge",long,folds,feature_cols=["adv_z"],tune=False).predictions
    assert not result.empty
    assert not ((result["ticker"]=="A")&(result["time_idx"].between(180,242))).any()
    assert ((result["ticker"]=="A")&(result["time_idx"]==243)).any()
    joined=result.merge(long[["date","ticker","liquidity_feature_support"]],on=["date","ticker"],validate="one_to_one")
    assert joined["liquidity_feature_support"].all()
