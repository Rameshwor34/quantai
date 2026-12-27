"""Fictional mandate data; no market/index observations."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.allocation import replay_allocation
from quantai.portfolio.benchmark_mandate import (
    MandateLimits,
    MandateSnapshot,
    benchmark_allocation_plan,
    exposure_matrix,
    solve_benchmark_mandate,
)


def example(n=14):
    rng = np.random.default_rng(513)
    idx = pd.date_range("2020-01-01", periods=n, tz="UTC")
    returns = pd.DataFrame(rng.normal(size=(n, 4)) * [.003, .02, .012, .035],
                           index=idx, columns=list("ABCD"))
    observed = pd.Series(idx + pd.Timedelta(hours=12), index=idx)
    classification = pd.DataFrame({
        "sector": ["software", "software", "industrial", "industrial"],
        "country": ["X", "Y", "X", "Y"],
        "currency": ["U", "V", "U", "V"],
    }, index=returns.columns)
    groups = exposure_matrix(classification, returns.columns).index
    limits = MandateLimits((.0, .8), .2, .035, 252, "USD",
                           pd.Series(.0, index=groups), pd.Series(.8, index=groups),
                           pd.Series(.12, index=groups))

    def snapshot(label):
        return MandateSnapshot(
            label, pd.Series([.25] * 4, index=returns.columns),
            label, label - pd.Timedelta(hours=2), "1" * 64, classification,
            idx[0], idx[0] - pd.Timedelta(hours=1), "2" * 64,
        )

    return returns, observed, snapshot, limits


def fit(*, snapshot_changes=None, limit_changes=None, train_changes=None, observation_changes=None):
    x, o, snapshot, limits = example()
    train = x.iloc[:9] if train_changes is None else train_changes(x.iloc[:9].copy())
    s = snapshot(x.index[9])
    if snapshot_changes:
        s = replace(s, **snapshot_changes(s))
    if limit_changes:
        limits = replace(limits, **limit_changes(limits))
    obs = o.iloc[:9] if observation_changes is None else observation_changes(o.iloc[:9].copy())
    return solve_benchmark_mandate(train, s, limits, return_observed_at=obs, expected_return_labels=x.index[:9])


def test_independent_matrix_risk_and_constraint_reconciliation():
    r = fit()
    w, b, c = r["weights"], r["benchmark_weights"], r["annual_covariance"]
    a = w - b
    assert w.sum() == pytest.approx(1)
    assert w.min() >= 0
    assert w.max() <= .8 + 1e-8
    assert np.max(np.abs(a)) <= .2 + 1e-8
    assert r["annual_variance"] == pytest.approx(w @ c @ w)
    assert r["forecast_tracking_error"] == pytest.approx(np.sqrt(a @ c @ a))
    assert r["forecast_tracking_error"] <= .035 + 1e-8
    assert r["annual_variance"] <= b @ c @ b
    for dim in ["sector", "country", "currency"]:
        rows = r["exposure_matrix"].loc[dim]
        assert (rows.sum(axis=0) == 1).all()
        g = r["group_diagnostics"].loc[dim]
        np.testing.assert_allclose(g["weight"], rows @ w)
        np.testing.assert_allclose(g["active_weight"], rows @ a)
        assert (g["weight"] <= g["max_weight"] + 1e-8).all()
        assert (g["weight"] >= g["min_weight"] - 1e-8).all()
        assert (g["active_weight"].abs() <= g["max_abs_active"] + 1e-8).all()
    assert r["benchmark_feasible"]
    assert r["max_constraint_violation"] <= r["numerical_tolerance"]


def test_two_asset_analytic_optimum_with_active_cap():
    idx = pd.date_range("2020-01-01", periods=9, tz="UTC")
    x = pd.DataFrame({
        "A": [.001, -.001, .002, -.002, 0., .001, -.001, 0.],
        "B": [.03, .02, -.03, -.02, .01, -.01, .02, -.02],
    }, index=idx[:-1])
    b = pd.Series([.5, .5], index=x.columns)
    cls = pd.DataFrame({"sector": ["s", "s"], "country": ["x", "x"],
                        "currency": ["u", "u"]}, index=x.columns)
    groups = exposure_matrix(cls, x.columns).index
    s = MandateSnapshot(idx[-1], b, idx[-1], idx[-1] - pd.Timedelta(hours=1), "a"*64,
                        cls, idx[0], idx[0], "b"*64)
    m = MandateLimits((0, 1), .04, 1, 252, "USD", pd.Series(0., index=groups),
                      pd.Series(1., index=groups), pd.Series(1., index=groups))
    r = solve_benchmark_mandate(x, s, m,
                                 return_observed_at=pd.Series(idx[:-1] + pd.Timedelta(hours=1), index=x.index),
                                 expected_return_labels=x.index)
    c = r["annual_covariance"].to_numpy()
    unconstrained = (c[1, 1] - c[0, 1]) / (c[0, 0] + c[1, 1] - 2*c[0, 1])
    assert unconstrained > .54
    assert r["weights"]["A"] == pytest.approx(.54, abs=1e-7)
    # Independently enumerate all 2-asset feasible weights.
    grid = np.linspace(.46, .54, 801)
    q = np.stack([grid, 1-grid], axis=1)
    variance = np.einsum("ij,jk,ik->i", q, c, q)
    assert r["annual_variance"] == pytest.approx(variance.min(), abs=1e-9)


def test_binding_tracking_error_vs_relaxed_optimum():
    tight = fit(limit_changes=lambda _: {"max_tracking_error": .002})
    loose = fit(limit_changes=lambda _: {"max_tracking_error": .2})
    assert tight["forecast_tracking_error"] == pytest.approx(.002, abs=1e-8)
    assert tight["annual_variance"] > loose["annual_variance"]
    assert loose["forecast_tracking_error"] > tight["forecast_tracking_error"]


def test_zero_tracking_error_forces_benchmark_when_covariance_positive_definite():
    r = fit(limit_changes=lambda _: {"max_tracking_error": 0.})
    np.testing.assert_allclose(r["weights"], r["benchmark_weights"], atol=1e-7, rtol=0)
    assert r["forecast_tracking_error"] <= 1e-8


def test_sector_aggregate_constraint_changes_portfolio_and_is_binding():
    loose = fit(limit_changes=lambda _: {"group_max_active": _.group_max_active * 5})
    caps = loose["group_diagnostics"]["max_abs_active"].copy()
    caps[("sector", "software")] = 0.
    caps[("sector", "industrial")] = 0.
    tight = fit(limit_changes=lambda _: {"group_max_active": caps})
    assert tight["group_diagnostics"].loc[("sector", "software"), "weight"] == pytest.approx(.5, abs=1e-8)
    assert tight["annual_variance"] >= loose["annual_variance"] - 1e-10


def test_infeasible_absolute_group_cap_not_silently_relaxed():
    def caps(m):
        max_weight = m.group_max.copy()
        max_weight[("sector", "software")] = .4
        max_weight[("sector", "industrial")] = .4
        return {"group_max": max_weight}
    with pytest.raises(ValueError, match="did not return an optimal target"):
        fit(limit_changes=caps)


def test_benchmark_not_feasible_under_absolute_cap_but_target_is():
    def caps(m):
        minimum = m.group_min.copy()
        minimum[("sector", "software")] = .53
        return {"group_min": minimum}
    r = fit(limit_changes=caps)
    assert not r["benchmark_feasible"]
    assert r["group_diagnostics"].loc[("sector", "software"), "weight"] >= .53 - 1e-8


@pytest.mark.parametrize("change", [
    lambda s: {"benchmark_weights": s.benchmark_weights.iloc[:-1]},
    lambda s: {"benchmark_weights": s.benchmark_weights * .95},
    lambda s: {"benchmark_weights": pd.Series([-.1, .4, .4, .3], index=s.benchmark_weights.index)},
    lambda s: {"weights_observed_at": s.decision_at},
    lambda s: {"weights_effective_at": s.decision_at + pd.Timedelta(days=1)},
    lambda s: {"weights_receipt_sha256": "missing"},
    lambda s: {"classifications_observed_at": s.decision_at + pd.Timedelta(days=1)},
    lambda s: {"classifications_effective_at": s.decision_at + pd.Timedelta(days=1)},
    lambda s: {"classifications": s.classifications.iloc[:-1]},
    lambda s: {"classifications": s.classifications.assign(sector="unknown")},
    lambda s: {"classifications": s.classifications.assign(currency=None)},
    lambda s: {"classifications": s.classifications.assign(extra="foo")},
    lambda s: {"decision_at": s.decision_at.tz_localize(None)},
])
def test_invalid_or_unavailable_mandate_claims_rejected(change):
    with pytest.raises(ValueError):
        fit(snapshot_changes=change)


@pytest.mark.parametrize("change", [
    lambda m: {"group_max_active": m.group_max_active.iloc[:-1]},
    lambda m: {"group_max": m.group_max * np.nan},
    lambda m: {"group_min": m.group_min + .9},
    lambda m: {"bounds": (-.1, .9)},
    lambda m: {"max_name_active": -.1},
    lambda m: {"max_name_active": "0.1"},
    lambda m: {"max_tracking_error": np.inf},
    lambda m: {"periods_per_year": 0},
    lambda m: {"base_currency": ""},
])
def test_invalid_mandate_limit_rejected(change):
    with pytest.raises(ValueError):
        fit(limit_changes=change)


@pytest.mark.parametrize("change", [
    lambda o: o.iloc[:-1],
    lambda o: o + pd.Timedelta(days=3),
    lambda o: o - pd.Timedelta(days=1),
    lambda o: o.dt.tz_localize(None),
])
def test_unavailable_return_observation_rejected(change):
    with pytest.raises(ValueError):
        fit(observation_changes=change)


def test_reordered_classifications_weights_limits_and_returns_are_label_aligned():
    a = fit()
    b = fit(snapshot_changes=lambda s: {
        "benchmark_weights": s.benchmark_weights.iloc[::-1],
        "classifications": s.classifications.iloc[::-1],
    }, limit_changes=lambda m: {"group_max": m.group_max.iloc[::-1]},
        train_changes=lambda x: x[x.columns[::-1]])
    np.testing.assert_allclose(a["weights"], b["weights"].reindex(a["weights"].index), atol=1e-7)


def test_frozen_prior_only_targets_and_existing_cost_replay():
    x, o, snapshots, limits = example()
    schedule = x.index[8::3]
    inputs = dict(snapshots=[snapshots(d) for d in schedule], limits=limits, lookback=8,
                  rebalance_every=3, evaluation_start=schedule[0])
    plan = benchmark_allocation_plan(x, return_observed_at=o, expected_return_labels=x.index, **inputs)
    later = x.copy()
    later.loc[schedule[0]:] *= 2
    other = benchmark_allocation_plan(later, return_observed_at=o, expected_return_labels=x.index, **inputs)
    pd.testing.assert_series_equal(plan.targets.iloc[0], other.targets.iloc[0])
    assert not np.allclose(plan.targets.iloc[1], other.targets.iloc[1])
    assert (plan.audit["train_end"] < plan.audit.index).all()
    assert (plan.audit["latest_return_observed_at"] < plan.audit.index).all()
    net = replay_allocation(x, plan, cost_bps=20.)
    gross = replay_allocation(x, plan, cost_bps=0.)
    assert net["evaluation_complete"]
    assert net["path"]["cost"].sum() > 0
    assert net["path"]["nav"].iloc[-1] < gross["path"]["nav"].iloc[-1]
    assert (net["path"]["rebalance"].loc[schedule]).all()


def test_truncated_future_preserves_first_decision_and_missing_snapshot_fails():
    x, o, snapshots, limits = example()
    schedule = x.index[8::3]
    inputs = dict(limits=limits, lookback=8, rebalance_every=3, evaluation_start=schedule[0])
    full = benchmark_allocation_plan(x, return_observed_at=o, expected_return_labels=x.index,
                                     snapshots=[snapshots(d) for d in schedule], **inputs)
    cut = benchmark_allocation_plan(x.iloc[:10], return_observed_at=o.iloc[:10], expected_return_labels=x.index[:10],
                                    snapshots=[snapshots(schedule[0])], **inputs)
    pd.testing.assert_series_equal(cut.targets.iloc[0], full.targets.iloc[0])
    with pytest.raises(ValueError, match="one exact"):
        benchmark_allocation_plan(x, return_observed_at=o, expected_return_labels=x.index,
                                  snapshots=[snapshots(schedule[0])], **inputs)


def test_zero_covariance_no_invented_tracking_risk():
    r = fit(train_changes=lambda x: x * 0.)
    assert r["annual_variance"] == 0.
    assert r["forecast_tracking_error"] == 0.

def test_missing_expected_return_session_cannot_be_silently_dropped():
    x, o, snapshots, limits = example()
    training = x.iloc[:9].drop(x.index[3])
    with pytest.raises(ValueError, match="complete observation calendar"):
        solve_benchmark_mandate(training, snapshots(x.index[9]), limits,
                                return_observed_at=o.loc[training.index], expected_return_labels=x.index[:9])


def test_tiny_covariance_scaled_objective_preserves_numerical_solution():
    normal = fit()
    tiny = fit(train_changes=lambda x: x * 1e-50)
    comparable = fit(limit_changes=lambda _: {"max_tracking_error": .99})
    np.testing.assert_allclose(tiny["weights"], comparable["weights"], atol=1e-7)
    assert tiny["annual_variance"] == pytest.approx(comparable["annual_variance"] * 1e-100, rel=1e-6, abs=0)
    assert tiny["forecast_tracking_error"] < normal["forecast_tracking_error"]


def test_snapshot_classification_revision_only_changes_later_decisions():
    x, o, snapshot, limits = example()
    schedule = x.index[8::3]
    s = [snapshot(d) for d in schedule]
    revision = s[1].classifications.copy()
    revision.loc["A", "country"] = "Y"
    revision.loc["B", "country"] = "X"
    updated = [s[0], replace(s[1], classifications=revision,
                             classifications_observed_at=schedule[1] - pd.Timedelta(hours=1))]
    kwargs = dict(return_observed_at=o, expected_return_labels=x.index, limits=limits,
                  lookback=8, rebalance_every=3, evaluation_start=schedule[0])
    old = benchmark_allocation_plan(x, snapshots=s, **kwargs)
    new = benchmark_allocation_plan(x, snapshots=updated, **kwargs)
    pd.testing.assert_series_equal(old.targets.iloc[0], new.targets.iloc[0])
    assert old.audit.iloc[1]["group_diagnostics"] != new.audit.iloc[1]["group_diagnostics"]


def test_valid_country_code_na_is_not_confused_with_missing_data():
    x, _, snapshot, _ = example()
    cls = snapshot(x.index[9]).classifications.copy()
    cls.loc["A", "country"] = "NA"  # Namibia country code
    m = exposure_matrix(cls, x.columns)
    assert m.loc[("country", "NA"), "A"] == 1
