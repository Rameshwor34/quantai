"""Portfolio optimisers and risk measures.

- CVaR programme (Rockafellar & Uryasev, 2002):
      min_{w,z} z + 1/((1-alpha)T) * sum_t max(0, -w^T r_t - z)
  with sum(w) = 1 and box bounds.
- Mean-variance with Ledoit-Wolf shrinkage covariance (refs [10]).
- 1/N baseline (ref [9]).
- Rolling VaR/CVaR and stress windows.
"""

from __future__ import annotations

from collections.abc import Iterable

import cvxpy as cp
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from quantai.portfolio.hrp import hrp_weights


def _validate(alpha: float, bounds: tuple[float, float], n: int) -> tuple[float, float]:
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha must be in (0, 1)")
    lo, hi = float(bounds[0]), float(bounds[1])
    if lo > hi:
        raise ValueError("bounds lower must be <= upper")
    if lo < -1.0 or hi > 1.0:
        raise ValueError("bounds must lie inside [-1, 1]")
    if n * lo > 1.0 + 1e-9 or n * hi < 1.0 - 1e-9:
        raise ValueError(f"bounds {bounds} are infeasible for {n} assets with sum(w)=1")
    return lo, hi


def _project_to_bounds(w: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Project onto {sum w = 1, lo <= w <= hi} (water-filling)."""
    w = np.clip(w, lo, hi)
    for _ in range(100):
        diff = 1.0 - w.sum()
        if abs(diff) < 1e-12:
            break
        if diff > 0:
            room = hi - w
        else:
            room = w - lo
        room = np.maximum(room, 0.0)
        total_room = room.sum()
        if total_room <= 1e-15:
            break
        w = w + diff * room / total_room
        w = np.clip(w, lo, hi)
    return w


def equal_weight_weights(returns: pd.DataFrame, bounds: tuple[float, float] = (0.0, 1.0)) -> pd.Series:
    cols = list(returns.columns)
    n = len(cols)
    lo, hi = _validate(0.95, bounds, n)
    w = _project_to_bounds(np.full(n, 1.0 / n), lo, hi)
    return pd.Series(w, index=cols, name="weight")


def shrunk_covariance(returns: pd.DataFrame) -> pd.DataFrame:
    """Ledoit-Wolf nonlinear shrinkage of the covariance matrix (ref [10])."""
    x = returns.dropna(axis=1, how="all")
    x = x.fillna(0.0) if x.isna().any().any() else x
    lw = LedoitWolf().fit(x.to_numpy(dtype=float))
    return pd.DataFrame(lw.covariance_, index=x.columns, columns=x.columns)


def min_variance_weights(
    returns: pd.DataFrame,
    bounds: tuple[float, float] = (0.0, 1.0),
    *,
    cov: pd.DataFrame | None = None,
) -> pd.Series:
    cols = list(returns.columns)
    n = len(cols)
    lo, hi = _validate(0.95, bounds, n)
    if n == 1:
        return pd.Series([1.0], index=cols, name="weight")
    c = (cov if cov is not None else shrunk_covariance(returns)).reindex(index=cols, columns=cols).to_numpy(dtype=float)
    c = c + np.eye(n) * 1e-12
    w_var = cp.Variable(n)
    prob = cp.Problem(cp.Minimize(cp.quad_form(w_var, cp.psd_wrap(c))), [cp.sum(w_var) == 1, w_var >= lo, w_var <= hi])
    prob.solve(solver=cp.CLARABEL)
    if w_var.value is None:
        return equal_weight_weights(returns, bounds)
    w = _project_to_bounds(np.asarray(w_var.value, dtype=float), lo, hi)
    return pd.Series(w, index=cols, name="weight")


def mean_variance_weights(
    returns: pd.DataFrame,
    bounds: tuple[float, float] = (0.0, 1.0),
    *,
    rf: float = 0.0,
) -> pd.Series:
    """Long-only maximum-Sharpe portfolio using Ledoit-Wolf shrinkage covariance."""
    cols = list(returns.columns)
    n = len(cols)
    lo, hi = _validate(0.95, bounds, n)
    if n == 1:
        return pd.Series([1.0], index=cols, name="weight")
    cov_df = shrunk_covariance(returns)
    mu = returns.fillna(0.0).mean().to_numpy(dtype=float)
    cov = cov_df.to_numpy(dtype=float) + np.eye(n) * 1e-12

    def neg_sharpe(w: np.ndarray) -> float:
        var = float(w @ cov @ w)
        vol = np.sqrt(max(var, 1e-18))
        return -(float(w @ mu) - rf) / vol

    x0 = _project_to_bounds(np.full(n, 1.0 / n), lo, hi)
    res = minimize(
        neg_sharpe,
        x0,
        method="SLSQP",
        bounds=[(lo, hi)] * n,
        constraints=[{"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)}],
        options={"maxiter": 500, "ftol": 1e-12},
    )
    w = res.x if res.x is not None and np.all(np.isfinite(res.x)) else x0
    w = _project_to_bounds(np.asarray(w, dtype=float), lo, hi)
    return pd.Series(w, index=cols, name="weight")


def min_cvar_weights(
    returns: pd.DataFrame,
    alpha: float = 0.95,
    bounds: tuple[float, float] = (0.0, 1.0),
) -> pd.Series:
    """Solve the CVaR linear programme (Rockafellar & Uryasev, 2002) with cvxpy."""
    cols = list(returns.columns)
    n = len(cols)
    lo, hi = _validate(alpha, bounds, n)
    if n == 1:
        return pd.Series([1.0], index=cols, name="weight")
    r = returns.fillna(0.0).to_numpy(dtype=float)
    t = r.shape[0]
    w = cp.Variable(n)
    z = cp.Variable()
    u = cp.Variable(t, nonneg=True)
    port = r @ w
    objective = cp.Minimize(z + cp.sum(u) / ((1.0 - alpha) * t))
    constraints = [u >= -port - z, cp.sum(w) == 1, w >= lo, w <= hi]
    prob = cp.Problem(objective, constraints)
    solved = False
    for solver in (cp.CLARABEL, cp.ECOS, cp.SCS):
        try:
            prob.solve(solver=solver)
            if w.value is not None and prob.status in {"optimal", "optimal_inaccurate"}:
                solved = True
                break
        except Exception:  # noqa: BLE001
            continue
    if not solved or w.value is None:
        return equal_weight_weights(returns, bounds)
    wv = _project_to_bounds(np.asarray(w.value, dtype=float), lo, hi)
    return pd.Series(wv, index=cols, name="weight")


def empirical_var_cvar(returns, alpha: float = 0.95) -> tuple[float, float]:
    """Historical VaR and CVaR as positive loss fractions."""
    r = np.asarray(returns, dtype=float).ravel()
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return 0.0, 0.0
    q = float(np.quantile(r, 1.0 - alpha))
    tail = r[r <= q]
    var = float(max(0.0, -q))
    cvar = float(max(0.0, -(tail.mean() if len(tail) else q)))
    return var, cvar


def rolling_var_cvar(
    returns: pd.Series | np.ndarray,
    *,
    window: int = 60,
    alpha: float = 0.95,
) -> pd.DataFrame:
    """Rolling historical VaR and CVaR on a trailing window."""
    if isinstance(returns, pd.Series):
        s = returns.astype(float)
    else:
        s = pd.Series(np.asarray(returns, dtype=float))
    rows = []
    vals = s.to_numpy(dtype=float)
    for i in range(window, len(vals) + 1):
        win = vals[i - window : i]
        v, c = empirical_var_cvar(win, alpha)
        rows.append({"date": s.index[i - 1], "var": v, "cvar": c})
    out = pd.DataFrame(rows)
    if not out.empty:
        out["date"] = pd.to_datetime(out["date"])
    return out


def stress_windows(
    returns: pd.DataFrame,
    weights: pd.Series,
    *,
    top_n: int = 4,
    window: int = 20,
) -> list[dict]:
    """Worst non-overlapping `window`-period stress windows of the weighted portfolio."""
    w = weights.reindex(returns.columns).fillna(0.0).to_numpy(dtype=float)
    port = pd.Series(returns.fillna(0.0).to_numpy(dtype=float) @ w, index=pd.to_datetime(returns.index))
    if len(port) < window:
        return []
    roll = (1.0 + port).rolling(window).apply(np.prod, raw=True) - 1.0
    remaining = roll.dropna().sort_values()
    picked: list[tuple[int, int]] = []
    out: list[dict] = []
    for end in remaining.index:
        pos = int(port.index.get_loc(end))
        start = pos - window + 1
        if any(not (pos < s or start > e) for s, e in picked):
            continue
        picked.append((start, pos))
        seg = port.iloc[start : pos + 1]
        var, cvar = empirical_var_cvar(seg, 0.95)
        out.append(
            {
                "start": port.index[start].date().isoformat(),
                "end": port.index[pos].date().isoformat(),
                "portfolio_return": float(seg.add(1.0).prod() - 1.0),
                "var_95": var,
                "cvar_95": cvar,
                "worst_day": float(seg.min()),
            }
        )
        if len(out) >= top_n:
            break
    return out


def _clean_returns(returns: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(returns, pd.DataFrame):
        returns = pd.DataFrame(returns)
    x = returns.apply(pd.to_numeric, errors="coerce")
    x = x.dropna(axis=1, how="all")
    if x.shape[1] == 0:
        raise ValueError("returns frame has no columns with data")
    return x.fillna(0.0)


def portfolio_metrics(
    returns: pd.DataFrame,
    weights: pd.Series,
    *,
    alpha: float = 0.95,
    periods_per_year: float = 252.0,
) -> dict:
    x = returns.fillna(0.0)
    w = weights.reindex(x.columns).fillna(0.0).to_numpy(dtype=float)
    port = pd.Series(x.to_numpy(dtype=float) @ w, index=pd.to_datetime(x.index))
    mean = float(port.mean())
    vol_d = float(port.std(ddof=1)) if len(port) > 1 else 0.0
    ann_ret = float((1.0 + port).prod() ** (periods_per_year / max(1, len(port))) - 1.0)
    ann_vol = float(vol_d * np.sqrt(periods_per_year))
    sharpe = float(mean / vol_d * np.sqrt(periods_per_year)) if vol_d > 1e-15 else 0.0
    eq = (1.0 + port).cumprod()
    mdd = float(max(0.0, -(eq / eq.cummax() - 1.0).min()))
    var_a, cvar_a = empirical_var_cvar(port, alpha)
    var95, cvar95 = empirical_var_cvar(port, 0.95)
    w_arr = np.asarray(w, dtype=float)
    eff_n = float(1.0 / np.sum(w_arr**2)) if np.sum(w_arr**2) > 0 else 0.0
    return {
        "ann_return": ann_ret,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "max_drawdown": mdd,
        "var": var_a,
        "cvar": cvar_a,
        "var_95": var95,
        "cvar_95": cvar95,
        "effective_n": eff_n,
        "n_obs": int(len(port)),
        "periods_per_year": float(periods_per_year),
    }


def _max_return_portfolio(returns: pd.DataFrame, bounds: tuple[float, float]) -> np.ndarray:
    cols = list(returns.columns)
    n = len(cols)
    lo, hi = float(bounds[0]), float(bounds[1])
    mu = returns.fillna(0.0).mean().to_numpy(dtype=float)
    order = np.argsort(-mu)
    w = np.full(n, lo)
    remaining = 1.0 - lo * n
    for i in order:
        add = min(hi - lo, max(0.0, remaining))
        w[i] += add
        remaining -= add
    return _project_to_bounds(w, lo, hi)


def efficient_frontier(
    returns: pd.DataFrame,
    bounds: tuple[float, float] = (0.0, 1.0),
    *,
    n_points: int = 25,
    periods_per_year: float = 252.0,
) -> list[dict]:
    """Long-only frontier: minimum volatility for a grid of target annual returns."""
    x = _clean_returns(returns)
    cols = list(x.columns)
    n = len(cols)
    _validate(0.95, bounds, n)
    cov = shrunk_covariance(x).to_numpy(dtype=float) + np.eye(n) * 1e-12
    mu = x.mean().to_numpy(dtype=float)
    w_min = min_variance_weights(x, bounds, cov=pd.DataFrame(cov, index=cols, columns=cols)).to_numpy(dtype=float)
    r_min = float(w_min @ mu)
    w_max = _max_return_portfolio(x, bounds)
    r_max = float(w_max @ mu)
    targets = np.linspace(r_min, r_max, int(n_points))
    points: list[dict] = []
    for target in targets:
        if target <= r_min + 1e-12:
            w = w_min
        else:
            w_var = cp.Variable(n)
            cons = [cp.sum(w_var) == 1, w_var >= bounds[0], w_var <= bounds[1], mu @ w_var >= target]
            prob = cp.Problem(cp.Minimize(cp.quad_form(w_var, cp.psd_wrap(cov))), cons)
            try:
                prob.solve(solver=cp.CLARABEL)
            except Exception:  # noqa: BLE001
                continue
            if w_var.value is None:
                continue
            w = _project_to_bounds(np.asarray(w_var.value, dtype=float), bounds[0], bounds[1])
        variance = max(float(w @ cov @ w), 1e-18)
        vol = float(np.sqrt(variance * periods_per_year))
        ann_ret = float(target * periods_per_year)
        points.append(
            {
                "target_return": round(ann_ret, 6),
                "volatility": round(vol, 6),
                "sharpe": round(ann_ret / vol, 4) if vol > 1e-12 else 0.0,
            }
        )
    return points


def optimise_portfolio(
    returns: pd.DataFrame,
    method: str = "hrp",
    *,
    alpha: float = 0.95,
    bounds: tuple[float, float] = (0.0, 1.0),
    periods_per_year: float = 252.0,
) -> dict:
    """Optimise weights with one of: hrp, mean_variance, equal_weight, min_cvar, min_variance."""
    x = _clean_returns(returns)
    m = str(method).lower()
    _validate(alpha, bounds, x.shape[1])
    if m == "hrp":
        w = hrp_weights(x)
    elif m in {"mean_variance", "markowitz", "mv"}:
        w = mean_variance_weights(x, bounds)
        m = "mean_variance"
    elif m in {"equal_weight", "one_over_n", "1/n", "naive"}:
        w = equal_weight_weights(x, bounds)
        m = "equal_weight"
    elif m in {"min_cvar", "cvar"}:
        w = min_cvar_weights(x, alpha=alpha, bounds=bounds)
        m = "min_cvar"
    elif m in {"min_variance", "min_vol"}:
        w = min_variance_weights(x, bounds)
        m = "min_variance"
    else:
        raise ValueError(f"unknown method: {method}")
    w = w.reindex(x.columns).fillna(0.0)
    metrics = portfolio_metrics(x, w, alpha=alpha, periods_per_year=periods_per_year)
    return {
        "method": m,
        "alpha": float(alpha),
        "bounds": [float(bounds[0]), float(bounds[1])],
        "weights": {str(k): float(v) for k, v in w.items()},
        "VaR": float(metrics["var"]),
        "CVaR": float(metrics["cvar"]),
        "var_95": float(metrics["var_95"]),
        "cvar_95": float(metrics["cvar_95"]),
        "metrics": metrics,
    }


def weights_frame(weights: list[pd.Series]) -> pd.DataFrame:
    return pd.concat(weights, axis=1).T if weights else pd.DataFrame()


def iter_methods() -> Iterable[str]:
    return ("hrp", "mean_variance", "equal_weight", "min_cvar")
