"""Causal allocation research under an explicit, hypothetical execution model.

A fixed policy is selected by the researcher before the evaluation. We use
only returns strictly before each execution label to estimate the target.
Rebalancing occurs at the start of that observation, before its return.
Neither these assumptions nor the resulting synthetic NAVs establish
market execution, economic profitability, or investment recommendations.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, finite_returns, positive_integer
from quantai.portfolio.cvar import (
    _project_to_bounds,
    _validate,
    equal_weight_weights,
    min_variance_weights,
    shrunk_covariance,
)
from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.hrp import hrp_weights
from quantai.validate.inputs import validate_index


def concentration_diagnostics(weights: pd.Series) -> dict:
    """Long-only diversification statistics in weight units, not risk forecasts."""
    if not isinstance(weights, pd.Series) or not len(weights):
        raise ValueError("weights must be a nonempty labelled series")
    w = aligned_weights(weights, weights.index)
    if np.any(w < 0):
        raise ValueError("concentration diagnostics require long-only weights")
    hhi = float(w @ w)
    return {
        "hhi": hhi, "effective_assets": 1 / hhi, "max_weight": float(w.max()),
        "active_assets": int((w > 1e-12).sum()),
    }


def variance_contribution(weights: pd.Series, training: pd.DataFrame) -> dict:
    """Ex-ante Euler contributions from training-only shrunk covariance.

    Contributions are signed even without short weights, since negative
    covariances can hedge other holdings. Zero total variance is undefined.
    """
    x = finite_returns(training, min_rows=2)
    w = aligned_weights(weights, x.columns)
    cov = shrunk_covariance(x).to_numpy(dtype=float)
    marginal = cov @ w
    component = w * marginal
    total = float(component.sum())
    shares = component / total if total > 0 else None
    return {
        "variance": total,
        "variance_components": pd.Series(component, index=x.columns),
        "variance_shares": pd.Series(shares, index=x.columns) if shares is not None else None,
    }


@dataclass(frozen=True)
class AllocationPlan:
    """Targets and audit fields; generated from a single fixed policy, not selected by OOS scores."""

    targets: pd.DataFrame
    audit: pd.DataFrame
    evaluation_start: object
    method: str
    lookback: int
    rebalance_every: int
    bounds: tuple[float, float]


def allocation_plan(
    returns: pd.DataFrame, *, lookback: int = 120, rebalance_every: int = 20,
    evaluation_start=None, method: str = "equal_weight",
    bounds: tuple[float, float] = (0., 1.),
) -> AllocationPlan:
    """Generate targets with explicit OOS start and rolling pre-execution training.

    Methods: equal_weight, inverse_volatility (zero estimated volatility
    rejected), hrp or min_variance. The supplied date must be an actual
    observation label, and target constraints apply at execution, not between
    rebalances. Hyperparameter selection is outside this procedure.
    """
    x = finite_returns(returns, min_rows=3)
    if np.any(x.to_numpy() < -1):
        raise ValueError("asset simple returns cannot be below -100%")
    lookback = positive_integer(lookback, "lookback", minimum=3)
    rebalance_every = positive_integer(rebalance_every, "rebalance_every")
    lo, hi = _validate(.95, bounds, len(x.columns))
    if lo < 0:
        raise ValueError("this execution model requires long-only bounds")
    if method not in {"equal_weight", "hrp", "min_variance", "inverse_volatility"}:
        raise ValueError("unknown fixed allocation method")
    if evaluation_start is None:
        pos = lookback
    else:
        if evaluation_start not in x.index:
            raise ValueError("evaluation start must be an exact observed label")
        pos = int(x.index.get_loc(evaluation_start))
    if not lookback <= pos < len(x):
        raise ValueError("evaluation start requires a complete prior lookback and an OOS observation")
    targets = []
    diagnostics = []
    for i in range(pos, len(x), rebalance_every):
        train = x.iloc[i - lookback:i]
        if method == "equal_weight":
            w = equal_weight_weights(train, (lo, hi))
        elif method == "hrp":
            w = pd.Series(_project_to_bounds(hrp_weights(train).to_numpy(), lo, hi), index=train.columns)
        elif method == "min_variance":
            w = min_variance_weights(train, (lo, hi))
        else:
            vol = train.std(ddof=1).to_numpy()
            if not np.isfinite(vol).all() or (vol <= 0).any():
                raise ValueError("inverse volatility requires positive finite volatility for every asset")
            raw = 1. / vol
            w = pd.Series(_project_to_bounds(raw / raw.sum(), lo, hi), index=train.columns)
        a = aligned_weights(w, x.columns)
        if (a < lo - 1e-8).any() or (a > hi + 1e-8).any():
            raise ValueError("target violates execution weight bounds")
        targets.append(pd.Series(a, index=x.columns, name=x.index[i]))
        d = concentration_diagnostics(w)
        d.update(train_start=train.index[0], train_end=train.index[-1],
                 train_observations=len(train), forecast_variance=variance_contribution(w, train)["variance"])
        diagnostics.append(d)
    t = pd.DataFrame(targets)
    t.index.name = "execution"
    return AllocationPlan(t, pd.DataFrame(diagnostics, index=t.index), x.index[pos],
                          method, lookback, rebalance_every, (lo, hi))


def _execute(pre_assets: np.ndarray, nav: float, target: np.ndarray, cost_rate: float) -> tuple[float, float]:
    """Self-financing post-cost target NAV solves V'=V-c*sum|V'w_i-H_i|."""
    if not cost_rate:
        return nav, float(np.abs(nav * target - pre_assets).sum())
    left, right = 0., nav
    for _ in range(70):
        mid = (left + right) / 2
        traded = float(np.abs(mid * target - pre_assets).sum())
        if mid + cost_rate * traded > nav:
            right = mid
        else:
            left = mid
    post = (left + right) / 2
    return post, float(np.abs(post * target - pre_assets).sum())


def replay_allocation(
    returns: pd.DataFrame, plan: AllocationPlan, *, cost_bps: float = 0.,
) -> dict:
    """Replay fixed targets starting with unit cash; no implicit daily rebalancing.

    Proportional friction is charged on all dollar buys and sells, including
    the initial purchases, at the beginning of the period. Shorting, interest,
    taxes, slippage, impact, gaps, and fractional-share feasibility are absent.
    A zero-NAV ruin stops the path explicitly, rather than silently restarting.
    """
    x = finite_returns(returns)
    if np.any(x.to_numpy() < -1):
        raise ValueError("asset simple returns cannot be below -100%")
    if not np.isfinite(cost_bps) or not 0 <= cost_bps < 10000:
        raise ValueError("cost_bps must be finite and in [0,10000)")
    cost_rate = cost_bps / 10000
    t = plan.targets
    validate_index(t.index, "targets")
    if not len(t) or t.index[0] != plan.evaluation_start or not t.index.isin(x.index).all():
        raise ValueError("targets must start at evaluation_start and use observed execution labels")
    start = int(x.index.get_loc(plan.evaluation_start))
    lookback = positive_integer(plan.lookback, "plan lookback", minimum=3)
    cadence = positive_integer(plan.rebalance_every, "plan rebalance_every")
    expected_positions = list(range(start, len(x), cadence))
    if start < lookback or not t.index.equals(x.index[expected_positions]):
        raise ValueError("plan execution schedule does not match its declared OOS protocol")
    if not plan.audit.index.equals(t.index):
        raise ValueError("plan audit rows must align with executions")
    for i, (_, audit) in zip(expected_positions, plan.audit.iterrows(), strict=True):
        if (audit["train_start"] != x.index[i-lookback] or audit["train_end"] != x.index[i-1]
                or audit["train_observations"] != lookback):
            raise ValueError("plan training audit does not match its causal windows")
    lo, hi = _validate(.95, plan.bounds, len(x.columns))
    if lo < 0:
        raise ValueError("replay requires long-only targets")
    weights = {}
    for label, row in t.iterrows():
        w = aligned_weights(row, x.columns)
        if (w < lo - 1e-8).any() or (w > hi + 1e-8).any() or (w < 0).any():
            raise ValueError("target violates long-only execution bounds")
        weights[label] = w
    assets = np.zeros(len(x.columns))
    nav = 1.
    rows, holdings = [], []
    for label, row in x.loc[plan.evaluation_start:].iterrows():
        pre = nav
        cost, traded = 0., 0.
        if label in weights:
            post, traded = _execute(assets, pre, weights[label], cost_rate)
            cost = cost_rate * traded
            if not np.isclose(post + cost, pre, rtol=1e-10, atol=1e-12):
                raise ArithmeticError("self-financing reconciliation failed")
            assets = post * weights[label]
        assets *= 1 + row.to_numpy(dtype=float)
        nav = float(assets.sum())
        if not np.isfinite(nav):
            raise ValueError("NAV overflow")
        rows.append((label, pre, nav, nav / pre - 1, cost, traded, traded / pre, label in weights))
        holdings.append(assets / nav if nav > 0 else np.full(len(assets), np.nan))
        if nav == 0:
            break
    path = pd.DataFrame(rows, columns=["date", "pre_nav", "nav", "net_return", "cost",
                                       "gross_traded", "gross_turnover", "rebalance"]).set_index("date")
    return {"path": path, "closing_weights": pd.DataFrame(holdings, index=path.index, columns=x.columns),
            "ruined": nav == 0, "cost_bps": float(cost_bps),
            "evaluation_start": plan.evaluation_start, "evaluation_complete": len(path) == len(x.loc[plan.evaluation_start:])}


def allocation_cost_sensitivity(returns: pd.DataFrame, plan: AllocationPlan, costs_bps) -> pd.DataFrame:
    """Replay the same frozen targets across friction assumptions, not retuned policies."""
    costs = list(costs_bps)
    if not costs or len(set(costs)) != len(costs):
        raise ValueError("sensitivity requires distinct cost scenarios")
    rows = []
    for cost in costs:
        result = replay_allocation(returns, plan, cost_bps=cost)
        path = result["path"]
        rows.append({"cost_bps": float(cost), "terminal_nav": path["nav"].iloc[-1],
                     "total_friction": path["cost"].sum(), "gross_turnover_sum": path["gross_turnover"].sum(),
                     "ruined": result["ruined"], "n_observations": len(path)})
    return pd.DataFrame(rows).set_index("cost_bps")


def allocation_oos_summary(result: dict, *, alpha: float = .95) -> dict:
    """OOS-path-only risk and assumptions, never in-sample optimizer fit metrics."""
    p = result["path"]
    r = p["net_return"]
    var, es = historical_loss_tail(r, alpha)
    nav = p["nav"].to_numpy()
    dd = nav / np.maximum.accumulate(np.r_[1., nav])[1:] - 1
    return {"n_observations": len(p), "evaluation_start": result["evaluation_start"],
            "evaluation_end": p.index[-1], "terminal_nav": float(nav[-1]),
            "total_return": float(nav[-1] - 1), "max_drawdown": float(dd.min()),
            "signed_var": var, "signed_es": es, "cost_bps": result["cost_bps"],
            "total_friction": float(p["cost"].sum()), "ruined": result["ruined"],
            "evaluation_complete": result["evaluation_complete"]}
