"""Generated mean-uncertainty witnesses and fixed published synthetic evaluation."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.cvar import shrunk_covariance
from quantai.portfolio.expected_return_robust import (
    MeanPolicy,
    MeanPrior,
    evaluate_expected_return_plan,
    expected_return_plan,
    expected_return_target,
)


def example(n=18):
    rng=np.random.default_rng(1618)
    idx=pd.date_range("2020-01-01",periods=n,tz="UTC")
    x=pd.DataFrame(rng.normal(size=(n,2))*[.005,.025]+[.02,.001],
                   index=idx,columns=["A","B"])
    obs=pd.Series(idx+pd.Timedelta(hours=12),index=idx)
    prior=MeanPrior(pd.Series({"A":0.,"B":.03}),idx[0]-pd.Timedelta(days=1),"a"*64,"stipulated model prior")
    policy=MeanPolicy(.5,1.,10.,4,(.2,.8),"USD")
    return x,obs,prior,policy


def fit(*, prior_changes=None, policy_changes=None, train_change=None, observation_change=None):
    x,o,p,m=example()
    if prior_changes:
        p=replace(p,**prior_changes(p))
    if policy_changes:
        m=replace(m,**policy_changes(m))
    train=x.iloc[:8] if train_change is None else train_change(x.iloc[:8].copy())
    obs=o.iloc[:8] if observation_change is None else observation_change(o.iloc[:8].copy())
    return expected_return_target(train,p,m,decision_at=x.index[8],
                                  expected_return_labels=x.index[:8],return_observed_at=obs)


def test_declared_prior_changes_mean_not_just_optimizer_label():
    no=fit(policy_changes=lambda _:{"shrinkage":0.,"uncertainty_radius":0.,"risk_aversion":0.})
    full=fit(policy_changes=lambda _:{"shrinkage":1.,"uncertainty_radius":0.,"risk_aversion":0.})
    np.testing.assert_allclose(no["shrunk_mean"],no["sample_mean"])
    np.testing.assert_allclose(full["shrunk_mean"],full["prior_mean"])
    assert no["weights"]["A"]==pytest.approx(.8,abs=1e-7)
    assert full["weights"]["B"]==pytest.approx(.8,abs=1e-7)


def test_independent_worst_mean_ellipsoid_witness_and_grid_objective():
    x,_,_,m=example()
    r=fit()
    c=shrunk_covariance(x.iloc[:8]).to_numpy()
    w=r["weights"].to_numpy()
    mu=r["shrunk_mean"].to_numpy()
    score=r["score"]
    np.testing.assert_allclose(mu,.5*r["sample_mean"]+.5*r["prior_mean"])
    assert score["per_observation_variance"]==pytest.approx(w@c@w)
    assert score["mean_uncertainty_penalty"]==pytest.approx(np.sqrt(w@c@w/m.effective_sample_size))
    delta=score["worst_mean_vector"].to_numpy()-mu
    assert delta@np.linalg.solve(c,delta)*m.effective_sample_size==pytest.approx(1.)
    assert score["worst_mean_vector"]@r["weights"]==pytest.approx(mu@w-score["mean_uncertainty_penalty"])
    q=np.stack([np.linspace(.2,.8,6001),np.linspace(.8,.2,6001)],axis=1)
    variance=np.einsum("ij,jk,ik->i",q,c,q)
    utility=q@mu-5*variance-np.sqrt(variance/m.effective_sample_size)
    assert score["utility"]>=utility.max()-1e-9


def test_full_shrinkage_does_not_fake_certainty_about_fixed_prior():
    r=fit(policy_changes=lambda _:{"shrinkage":1.})
    assert r["score"]["mean_uncertainty_penalty"]>0


def test_zero_covariance_constant_mean_equal_weight_witness():
    r=fit(train_change=lambda x:x*0.,prior_changes=lambda p:{"means":p.means*0.})
    np.testing.assert_allclose(r["weights"],[.5,.5])
    assert r["score"]["mean_uncertainty_penalty"]==0.
    assert r["score"]["per_observation_variance"]==0.
    assert r["solver_receipt"]["solver_status"]=="constant_objective_equal_weight_witness"


@pytest.mark.parametrize("change",[
    lambda p:{"means":p.means.iloc[:-1]},lambda p:{"receipt_sha256":"unknown"},
    lambda p:{"observed_at":pd.Timestamp("2021-01-01",tz="UTC")},
    lambda p:{"description":""},lambda p:{"means":pd.Series({"A":-.2,"B":-1.01})},
])
def test_invalid_or_late_mean_prior_rejected(change):
    with pytest.raises(ValueError):
        fit(prior_changes=change)


@pytest.mark.parametrize("change",[
    lambda p:{"shrinkage":1.1},lambda p:{"uncertainty_radius":-1.},
    lambda p:{"risk_aversion":-1.},lambda p:{"effective_sample_size":9},
    lambda p:{"bounds":(-.1,.8)},lambda p:{"base_currency":""},
])
def test_invalid_stipulated_policy_rejected(change):
    with pytest.raises(ValueError):
        fit(policy_changes=change)


def test_prior_window_calendar_and_late_receipts_rejected():
    with pytest.raises(ValueError,match="complete observation calendar"):
        fit(train_change=lambda x:x.iloc[:-1])
    with pytest.raises(ValueError,match="strictly before"):
        fit(observation_change=lambda o:o+pd.Timedelta(days=2))


def test_future_perturbation_and_truncation_preserve_first_target():
    x,o,p,m=example()
    args=dict(return_observed_at=o,expected_return_labels=x.index,lookback=8,
              rebalance_every=5,evaluation_start=x.index[8],method="optimized")
    original=expected_return_plan(x,p,m,**args)
    altered=x.copy()
    altered.iloc[8:]*=3
    perturbed=expected_return_plan(altered,p,m,**args)
    cut=expected_return_plan(x.iloc[:9],p,m,**(args|{"return_observed_at":o.iloc[:9],"expected_return_labels":x.index[:9]}))
    pd.testing.assert_series_equal(original.targets.iloc[0],perturbed.targets.iloc[0])
    pd.testing.assert_series_equal(original.targets.iloc[0],cut.targets.iloc[0])
    assert original.audit.iloc[1]["forecast_period_mean"]!=perturbed.audit.iloc[1]["forecast_period_mean"]
    assert (original.audit["latest_return_observed_at"]<original.audit.index).all()
    result=evaluate_expected_return_plan(x,original,cost_bps=10.)
    assert result["complete_costed_path"] and result["complete_zero_cost_path"]
    assert result["costed_replay"]["terminal_nav"]<result["zero_cost_replay"]["terminal_nav"]
    errors=[]
    for row in result["blocks"]:
        dates=x.loc[row["decision"]:row["evaluation_end"]]
        observed=float((dates@original.targets.loc[row["decision"]]).mean())
        assert row["observed_fixed_target_period_mean"]==pytest.approx(observed)
        errors.append(abs(row["forecast_fixed_target_period_mean"]-observed))
    assert result["mean_absolute_block_forecast_error"]==pytest.approx(np.mean(errors))


def test_pinned_synthetic_study_reports_every_policy_same_later_blocks():
    from pathlib import Path

    from quantai.backtest.source_admission import content_sha256
    from scripts.audit_expected_return_uncertainty import PROTOCOL, render_markdown, synthetic_study

    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    r=synthetic_study(root)
    assert len(r["panels"])==3 and "not untouched holdout" in r["scope"]
    assert r["receipt_sha256"]==content_sha256({k:v for k,v in r.items() if k!="receipt_sha256"})
    for panel in r["panels"]:
        assert [v["configuration"] for v in panel["variants"]]==PROTOCOL["methods"]
        dates=None
        for v in panel["variants"]:
            evaluation=v["evaluation"]
            assert evaluation["complete_costed_path"] and evaluation["complete_zero_cost_path"]
            assert evaluation["costed_replay"]["n_observations"]==180
            assert evaluation["costed_replay"]["terminal_nav"]<=evaluation["zero_cost_replay"]["terminal_nav"]+1e-10
            matched=[(b["decision"],b["evaluation_end"],b["observations"]) for b in evaluation["blocks"]]
            assert len(matched)==6
            if dates is None:
                dates=matched
            else:
                assert matched==dates
            assert all(pd.Timestamp(a["train_end"])<pd.Timestamp(d) for d,a in v["decision_receipts"].items())
    assert "shrunk_robust_mean" in render_markdown(r)


def test_ellipsoid_exceeding_simple_return_lower_bound_is_rejected():
    with pytest.raises(ValueError,match="impossible simple-return means"):
        fit(policy_changes=lambda p:{"uncertainty_radius":1e6})
