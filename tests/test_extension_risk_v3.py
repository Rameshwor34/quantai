import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.allocation import (
    allocation_cost_sensitivity,
    allocation_oos_summary,
    allocation_plan,
    concentration_diagnostics,
    replay_allocation,
    variance_contribution,
)


def panel():
    return pd.DataFrame({"a": [.01, -.01, .02, 1., 0., 0.], "b": [.03, -.03, .06, 0., 0., 0.]},
                        index=pd.date_range("2020-01-01", periods=6))


def test_training_boundaries_and_no_future_leakage():
    x = panel()
    p = allocation_plan(x, lookback=3, rebalance_every=2, method="inverse_volatility")
    assert list(p.targets.index) == list(x.index[[3, 5]])
    assert p.audit.iloc[0].train_end == x.index[2]
    assert p.targets.iloc[0].to_numpy() == pytest.approx([.75, .25])
    changed = x.copy()
    changed.iloc[3:] = [[100., -1.], [0., 50.], [4., 3.]]
    q = allocation_plan(changed, lookback=3, rebalance_every=2, method="inverse_volatility")
    pd.testing.assert_series_equal(p.targets.iloc[0], q.targets.iloc[0])
    assert not np.allclose(p.targets.iloc[1], q.targets.iloc[1])


def test_bounds_at_execution_and_concentration():
    p = allocation_plan(panel(), lookback=3, method="inverse_volatility", bounds=(.4, .6))
    assert p.targets.iloc[0].to_numpy() == pytest.approx([.6, .4])
    d = concentration_diagnostics(p.targets.iloc[0])
    assert d["hhi"] == pytest.approx(.52)
    assert d["effective_assets"] == pytest.approx(1/.52)
    assert d["max_weight"] == pytest.approx(.6)
    assert p.audit.iloc[0]["forecast_variance"] > 0


def test_euler_variance_identity_with_aligned_labels():
    train = panel().iloc[:3]
    d = variance_contribution(pd.Series({"b": .25, "a": .75}), train)
    assert d["variance_components"].sum() == pytest.approx(d["variance"])
    assert d["variance_shares"].sum() == pytest.approx(1.)
    z = variance_contribution(pd.Series({"a": .5, "b": .5}), train * 0)
    assert z["variance"] == 0
    assert z["variance_shares"] is None


def test_replay_drifts_then_rebalances_and_charges_initial_purchase():
    x = panel()
    p = allocation_plan(x, lookback=3, rebalance_every=2)
    r = replay_allocation(x, p, cost_bps=0)
    assert r["path"]["nav"].tolist() == pytest.approx([1.5, 1.5, 1.5])
    assert r["closing_weights"].iloc[0].tolist() == pytest.approx([2/3, 1/3])
    assert r["closing_weights"].iloc[1].tolist() == pytest.approx([2/3, 1/3])
    assert r["closing_weights"].iloc[2].tolist() == pytest.approx([.5, .5])
    assert r["path"]["gross_traded"].tolist() == pytest.approx([1., 0., .5])
    c = replay_allocation(x, p, cost_bps=100)["path"]
    assert c.iloc[0]["cost"] == pytest.approx(.01/1.01)
    assert c.iloc[0]["nav"] == pytest.approx(1.5/1.01)
    assert c.iloc[1]["cost"] == 0
    assert c.iloc[2]["nav"] + c.iloc[2]["cost"] == pytest.approx(c.iloc[2]["pre_nav"])
    assert np.allclose(c["cost"], .01*c["gross_traded"])


def test_frozen_target_sensitivity_and_oos_summary():
    x = panel()
    p = allocation_plan(x, lookback=3, rebalance_every=2)
    d = allocation_cost_sensitivity(x,p,[0,10,100])
    assert d["terminal_nav"].is_monotonic_decreasing
    assert d["total_friction"].is_monotonic_increasing
    r = replay_allocation(x,p,cost_bps=100)
    s = allocation_oos_summary(r)
    assert s["n_observations"] == 3
    assert s["terminal_nav"] == pytest.approx(d.loc[100,"terminal_nav"])
    assert s["evaluation_start"] == x.index[3]
    assert s["signed_es"] >= s["signed_var"]


def test_ruin_explicitly_stops_without_implicit_reinvestment():
    x = panel()
    x.iloc[3] = -1.
    p = allocation_plan(x,lookback=3,rebalance_every=3)
    r = replay_allocation(x,p)
    assert r["ruined"]
    assert not r["evaluation_complete"]
    assert len(r["path"]) == 1
    assert r["path"].iloc[-1]["nav"] == 0.
    assert r["closing_weights"].iloc[-1].isna().all()
    assert allocation_oos_summary(r)["max_drawdown"] == -1


def test_explicit_holdout_start_and_invalid_inputs():
    x=panel()
    p=allocation_plan(x,lookback=3,evaluation_start=x.index[4])
    assert p.targets.index[0] == x.index[4]
    assert p.audit.iloc[0]["train_start"] == x.index[1]
    with pytest.raises(ValueError):
        allocation_plan(x,lookback=3,evaluation_start=x.index[2])
    with pytest.raises(ValueError):
        allocation_plan(x,lookback=3,bounds=(-.1,1.))
    with pytest.raises(ValueError):
        allocation_plan(x*0,lookback=3,method="inverse_volatility")
    with pytest.raises(ValueError):
        replay_allocation(x,p,cost_bps=-1)
    with pytest.raises(ValueError):
        allocation_cost_sensitivity(x,p,[0,0])
    with pytest.raises(ValueError):
        allocation_plan(x,lookback=3,method="future_fit")

def test_replay_rejects_forged_training_witness():
    from dataclasses import replace
    x = panel()
    p = allocation_plan(x,lookback=3,rebalance_every=2)
    bad = p.audit.copy()
    bad.iloc[0,bad.columns.get_loc("train_end")] = x.index[3]
    with pytest.raises(ValueError,match="causal"):
        replay_allocation(x,replace(p,audit=bad))
    with pytest.raises(ValueError,match="schedule"):
        replay_allocation(x,replace(p,targets=p.targets.iloc[:1],audit=p.audit.iloc[:1]))
