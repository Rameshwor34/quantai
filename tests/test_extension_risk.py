"""Independent witnesses for six portfolio/risk integrity milestones (M13-M18)."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio import cvar, hrp, risk


def _returns(n=180):
    rng = np.random.default_rng(123)
    values = rng.normal(size=(n, 3)) * np.array([0.002, 0.01, 0.025]) + 0.0005
    return pd.DataFrame(values, columns=["A", "B", "C"], index=pd.bdate_range("2024-01-01", periods=n))


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), "bad"])
@pytest.mark.parametrize("fn", [cvar.shrunk_covariance, cvar.equal_weight_weights, cvar.mean_variance_weights,
                                cvar.min_cvar_weights, hrp.hrp_weights, risk.clean_returns_frame])
def test_m13_rejects_missing_or_invalid_observations(fn, bad):
    r = _returns().astype(object)
    r.iloc[0, 1] = bad
    with pytest.raises(ValueError, match="numeric|non-finite"):
        fn(r)


def test_m13_exact_asset_identity_and_duplicate_dates():
    r = _returns()
    with pytest.raises(ValueError, match="complete asset universe"):
        cvar.portfolio_metrics(r, pd.Series({"A": 0.5, "UNKNOWN": 0.5}))
    with pytest.raises(ValueError, match="unique"):
        risk.clean_returns_frame(pd.concat([r, r.iloc[[-1]]]))
    copy = r.copy()
    copy.columns = ["A", "A", "C"]
    with pytest.raises(ValueError, match="unique"):
        cvar.optimise_portfolio(copy)
    ordered = cvar.portfolio_metrics(r, pd.Series({"A": 0.5, "B": 0.3, "C": 0.2}))
    reverse = cvar.portfolio_metrics(r, pd.Series({"C": 0.2, "A": 0.5, "B": 0.3}))
    assert ordered == reverse


def test_m14_hrp_original_asset_mapping_matches_hand_oracle(monkeypatch):
    r = _returns()
    # Force a non-identity leaf ordering to make the previous bug deterministic.
    monkeypatch.setattr(hrp, "quasi_diagonal_order", lambda _link, _n: [2, 0, 1])
    cov = r.cov().to_numpy()
    sub = cov[:2, :2]
    inv = 1 / np.diag(sub)
    sub_w = inv / inv.sum()
    right_var = float(sub_w @ sub @ sub_w)
    left_var = cov[2, 2]
    left_w = right_var / (left_var + right_var)
    expected = np.r_[(1 - left_w) * sub_w, left_w]
    result = hrp.hrp_weights(r)
    assert result.index.tolist() == r.columns.tolist()
    assert result.to_numpy() == pytest.approx(expected)


def test_m15_hrp_box_bounds_and_explicit_policy():
    r = _returns()
    raw = hrp.hrp_weights(r)
    assert raw.max() > 0.45
    constrained = cvar.optimise_portfolio(r, method="hrp", bounds=(0.15, 0.45))
    weights = np.array(list(constrained["weights"].values()))
    assert weights.sum() == pytest.approx(1.0)
    assert weights.min() >= 0.15 - 1e-10
    assert weights.max() <= 0.45 + 1e-10
    assert "adjustment" in constrained["weight_policy"]
    with pytest.raises(ValueError, match="finite"):
        cvar.optimise_portfolio(r, bounds=(np.nan, 1.0))


def test_m15_failed_solver_never_masquerades_as_optimal(monkeypatch):
    r = _returns()
    monkeypatch.setattr(cvar, "minimize", lambda *a, **kw: SimpleNamespace(success=False, x=np.ones(3) / 3, message="failure"))
    with pytest.raises(ValueError, match="solver failed"):
        cvar.mean_variance_weights(r)
    monkeypatch.setattr(cvar.cp.Problem, "solve", lambda *a, **kw: None)
    with pytest.raises(ValueError, match="solver failed"):
        cvar.min_variance_weights(r)
    with pytest.raises(ValueError, match="solver failed"):
        cvar.min_cvar_weights(r)


def test_m16_covariance_validation_and_frontier_target_provenance():
    r = _returns()
    labels = r.columns
    asymmetric = pd.DataFrame([[1, 0.8, 0], [0.1, 1, 0], [0, 0, 1]], index=labels, columns=labels)
    indefinite = pd.DataFrame([[1, 2, 0], [2, 1, 0], [0, 0, 1]], index=labels, columns=labels)
    with pytest.raises(ValueError, match="symmetric"):
        cvar.min_variance_weights(r, cov=asymmetric)
    with pytest.raises(ValueError, match="positive semidefinite"):
        cvar.min_variance_weights(r, cov=indefinite)
    with pytest.raises(ValueError, match="labels"):
        cvar.min_variance_weights(r, cov=indefinite.iloc[:2, :2])
    points = cvar.efficient_frontier(r, bounds=(0, 0.7), n_points=6)
    assert len(points) == 6
    assert all(p["achieved_return"] >= p["target_return"] - 3e-5 for p in points)
    with pytest.raises(ValueError, match="n_points"):
        cvar.efficient_frontier(r, n_points=0)


def test_m17_drawdown_includes_initial_nav_and_risk_parameters_fail_closed():
    r = pd.DataFrame({"A": [-0.2, 0.1, 0.04]}, index=pd.date_range("2024-01-01", periods=3))
    weights = pd.Series({"A": 1.0})
    assert cvar.portfolio_metrics(r, weights)["max_drawdown"] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="alpha"):
        cvar.empirical_var_cvar([0.1, 0.2], 1.0)
    with pytest.raises(ValueError, match="non-finite"):
        cvar.empirical_var_cvar([0.1, np.nan], 0.95)
    with pytest.raises(ValueError, match="at least one"):
        cvar.empirical_var_cvar([], 0.95)
    with pytest.raises(ValueError, match="periods_per_year"):
        cvar.portfolio_metrics(r, weights, periods_per_year=0.0)
    with pytest.raises(ValueError, match="sum to one"):
        cvar.portfolio_metrics(r, pd.Series({"A": 0.9}))


def test_m18_rebalance_selection_uses_last_month_and_one_way_turnover(monkeypatch):
    r = _returns(360)
    calls = []

    def fake_opt(window, *args, **kwargs):
        calls.append(window.index[-1])
        return {"weights": {"A": 1.0 if len(calls) == 1 else 0.0,
                            "B": 0.0 if len(calls) == 1 else 1.0, "C": 0.0}}

    monkeypatch.setattr(risk, "optimise_portfolio", fake_opt)
    heat = risk.rolling_weights_heatmap(r, n_rebalances=2, lookback=60)
    assert len(heat["dates"]) == 2
    assert heat["dates"][-1] == r.index[-1].date().isoformat()
    assert heat["avg_turnover"] == pytest.approx(1.0)
    assert heat["lookback_observations"] == 60
    assert heat["errors"] == []
    with pytest.raises(ValueError, match="n_rebalances"):
        risk.rolling_weights_heatmap(r, n_rebalances=0)
    assert cvar.stress_windows(r, pd.Series({"A": 1.0, "B": 0.0, "C": 0.0}), top_n=0) == []
    assert list(cvar.rolling_var_cvar(r["A"], window=400).columns) == ["date", "var", "cvar"]


def test_m18_failed_rebalance_remains_visible(monkeypatch):
    r = _returns(360)

    def fail(*args, **kwargs):
        raise ValueError("optimisation failed")

    monkeypatch.setattr(risk, "optimise_portfolio", fail)
    out = risk.rolling_weights_heatmap(r, n_rebalances=3)
    assert out["dates"] == []
    assert len(out["errors"]) == 3
    assert out["errors"][-1]["date"] == r.index[-1].date().isoformat()
