"""Portfolio optimisers: HRP, mean-variance, 1/N and min-CVaR bounds."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.cvar import (
    efficient_frontier,
    empirical_var_cvar,
    equal_weight_weights,
    mean_variance_weights,
    min_cvar_weights,
    min_variance_weights,
)
from quantai.portfolio.hrp import hrp_weights
from quantai.portfolio.risk import risk_analysis


def _returns(seed: int = 3, n: int = 400, k: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    f = rng.normal(0.0004, 0.01, n)
    data = {}
    for i in range(k):
        beta = 0.3 + 0.2 * i
        data[f"A{i}"] = beta * f + rng.normal(0.0002, 0.006, n)
    idx = pd.bdate_range("2021-01-04", periods=n)
    return pd.DataFrame(data, index=idx)


def test_hrp_weights_sum_to_one_and_are_positive():
    r = _returns()
    w = hrp_weights(r)
    assert w.index.tolist() == r.columns.tolist()
    assert (w > 0).all()
    assert w.sum() == pytest.approx(1.0)
    # HRP is deterministic
    pd.testing.assert_series_equal(w, hrp_weights(r))


def test_hrp_respects_cluster_structure():
    # Two nearly independent clusters: HRP should put roughly equal capital in each cluster.
    rng = np.random.default_rng(0)
    n = 600
    a = rng.normal(0, 0.01, n)
    b = rng.normal(0, 0.01, n)
    r = pd.DataFrame(
        {
            "A1": a + rng.normal(0, 0.002, n),
            "A2": a + rng.normal(0, 0.002, n),
            "B1": b + rng.normal(0, 0.002, n),
            "B2": b + rng.normal(0, 0.002, n),
        }
    )
    w = hrp_weights(r)
    assert w[["A1", "A2"]].sum() == pytest.approx(0.5, abs=0.05)
    assert w[["B1", "B2"]].sum() == pytest.approx(0.5, abs=0.05)


def test_min_cvar_weights_respect_bounds_and_sum():
    r = _returns()
    for bounds in ((0.0, 1.0), (0.05, 0.4)):
        w = min_cvar_weights(r, alpha=0.95, bounds=bounds)
        assert w.sum() == pytest.approx(1.0, abs=1e-4)
        assert (w >= bounds[0] - 1e-4).all()
        assert (w <= bounds[1] + 1e-4).all()
        assert w.index.tolist() == r.columns.tolist()


def test_min_cvar_beats_equal_weight_on_in_sample_cvar():
    r = _returns(seed=5)
    w_cvar = min_cvar_weights(r, alpha=0.95, bounds=(0.0, 1.0))
    w_eq = equal_weight_weights(r, bounds=(0.0, 1.0))
    var_c, cvar_c = empirical_var_cvar(r.to_numpy() @ w_cvar.to_numpy(), 0.95)
    var_e, cvar_e = empirical_var_cvar(r.to_numpy() @ w_eq.to_numpy(), 0.95)
    assert cvar_c <= cvar_e + 1e-6


def test_mean_variance_and_min_variance_respect_bounds():
    r = _returns()
    for fn in (mean_variance_weights, min_variance_weights):
        w = fn(r, bounds=(0.0, 0.5))
        assert (w >= -1e-6).all() and (w <= 0.5 + 1e-6).all()


def test_equal_weight_respects_bounds_and_sums_to_one():
    r = _returns(k=5)
    w = equal_weight_weights(r, bounds=(0.0, 1.0))
    assert w.sum() == pytest.approx(1.0)
    assert np.allclose(w.to_numpy(), 0.2)
    w_hi = equal_weight_weights(r, bounds=(0.0, 0.3))
    assert (w_hi <= 0.3 + 1e-9).all() and (w_hi >= -1e-9).all()
    assert w_hi.sum() == pytest.approx(1.0)


def test_efficient_frontier_is_upward_sloping_in_vol():
    r = _returns()
    front = efficient_frontier(r, bounds=(0.0, 1.0), n_points=8, periods_per_year=252)
    vols = [p["volatility"] for p in front]
    rets = [p["target_return"] for p in front]
    assert len(front) >= 3
    # target returns are increasing; the frontier is the lower envelope in volatility
    assert all(b >= a - 1e-9 for a, b in zip(rets[:-1], rets[1:], strict=False))
    assert max(vols) > min(vols)


def test_empirical_var_cvar_hand_computed():
    r = np.array([-0.10, -0.05, 0.0, 0.02, 0.03, 0.01, -0.01, 0.04, 0.02, 0.0])
    var, cvar = empirical_var_cvar(r, alpha=0.9)
    # 10% quantile interpolates between -0.10 and -0.05 at position 0.9 -> -0.055 -> VaR 0.055;
    # the tail beyond it is the single -0.10 observation -> CVaR 0.10.
    assert var == pytest.approx(0.055)
    assert cvar == pytest.approx(0.10)
    assert cvar >= var
    var0, cvar0 = empirical_var_cvar(np.array([0.01, 0.02, 0.03]), alpha=0.95)
    assert var0 == 0.0 and cvar0 == 0.0


def test_risk_analysis_payload():
    r = _returns(seed=8)
    payload = risk_analysis(r, "hrp", alpha=0.95, bounds=(0.0, 1.0), periods_per_year=252, include_heatmap=False)
    assert set(payload["weights"]) == set(r.columns)
    assert sum(payload["weights"].values()) == pytest.approx(1.0, abs=1e-4)
    assert payload["VaR"] >= 0 and payload["CVaR"] >= payload["VaR"] - 1e-12
    assert payload["metrics"]["ann_vol"] > 0
    assert len(payload["comparison"]) >= 3
    assert len(payload["frontier"]) >= 2
    assert payload["stress"]
    assert payload["rolling"]
