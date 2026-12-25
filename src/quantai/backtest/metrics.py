"""Performance and risk metrics. Drawdown, VaR and CVaR are reported as positive magnitudes."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kurtosis as _kurtosis
from scipy.stats import skew as _skew


def _arr(returns) -> np.ndarray:
    r = np.asarray(returns, dtype=float).ravel()
    return r[np.isfinite(r)]


def sharpe(returns, periods_per_year: float = 252.0, rf: float = 0.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    ex = r - rf / periods_per_year
    sd = ex.std(ddof=1)
    if sd <= 1e-15:
        return 0.0
    return float(ex.mean() / sd * np.sqrt(periods_per_year))


def annual_volatility(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    return float(r.std(ddof=1) * np.sqrt(periods_per_year))


def cagr(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    growth = float(np.prod(1.0 + r))
    if growth <= 0:
        return -1.0
    return float(growth ** (periods_per_year / len(r)) - 1.0)


def equity_curve(returns) -> pd.Series:
    if isinstance(returns, pd.Series):
        return (1.0 + returns.fillna(0.0)).cumprod()
    r = np.asarray(returns, dtype=float)
    return pd.Series(np.cumprod(1.0 + np.nan_to_num(r, nan=0.0)))


def drawdown_series(returns) -> pd.Series:
    eq = equity_curve(returns)
    peak = eq.cummax().clip(lower=1.0)
    return eq / peak - 1.0


def max_drawdown(returns) -> float:
    """Maximum drawdown as a positive magnitude (e.g. 0.25 = -25%)."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    eq = np.cumprod(1.0 + r)
    peak = np.maximum(np.maximum.accumulate(eq), 1.0)
    dd = eq / peak - 1.0
    return float(max(0.0, -dd.min()))


def var_historical(returns, alpha: float = 0.95) -> float:
    """Historical VaR at confidence alpha as a positive loss fraction."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    q = float(np.quantile(r, 1.0 - alpha))
    return float(max(0.0, -q))


def cvar_historical(returns, alpha: float = 0.95) -> float:
    """Historical CVaR (expected shortfall) at confidence alpha, positive magnitude."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    q = float(np.quantile(r, 1.0 - alpha))
    tail = r[r <= q]
    if len(tail) == 0:
        return float(max(0.0, -q))
    return float(max(0.0, -tail.mean()))


def turnover(weights: pd.DataFrame) -> float:
    """Average one-way turnover sum_i |dw_i| per rebalance row."""
    if weights is None or weights.empty:
        return 0.0
    # All-NaN rows are hold instructions, not liquidation/re-entry.
    w = weights.dropna(how="all").fillna(0.0)
    if w.empty:
        return 0.0
    diffs = w.diff()
    diffs.iloc[0] = w.iloc[0]
    per_row = diffs.abs().sum(axis=1)
    active = per_row[per_row > 0]
    if len(active) == 0:
        return 0.0
    return float(active.mean())


def sortino(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    downside = r[r < 0]
    if len(downside) == 0:
        return float("inf") if r.mean() > 0 else 0.0
    dd = np.sqrt(np.mean(downside**2))
    if dd <= 1e-15:
        return 0.0
    return float(r.mean() / dd * np.sqrt(periods_per_year))


def summarize(
    returns,
    *,
    periods_per_year: float = 252.0,
    weights: pd.DataFrame | None = None,
) -> dict:
    """Headline metrics for a return series (gross or net)."""
    r = _arr(returns)
    n = len(r)
    if n == 0:
        return {
            "sharpe": 0.0,
            "sharpe_per_period": 0.0,
            "cagr": 0.0,
            "annual_volatility": 0.0,
            "max_drawdown": 0.0,
            "var_95": 0.0,
            "cvar_95": 0.0,
            "turnover": 0.0,
            "skew": 0.0,
            "kurtosis": 3.0,
            "hit_rate": 0.0,
            "total_return": 0.0,
            "n_obs": 0,
        }
    sd = r.std(ddof=1) if n > 1 else 0.0
    sr_per = float(r.mean() / sd) if sd > 1e-15 else 0.0
    return {
        "sharpe": float(sr_per * np.sqrt(periods_per_year)),
        "sharpe_per_period": sr_per,
        "cagr": cagr(r, periods_per_year),
        "annual_volatility": annual_volatility(r, periods_per_year),
        "max_drawdown": max_drawdown(r),
        "var_95": var_historical(r, 0.95),
        "cvar_95": cvar_historical(r, 0.95),
        "turnover": turnover(weights) if weights is not None else 0.0,
        "skew": float(_skew(r, bias=False)) if n > 2 and sd > 1e-15 else 0.0,
        "kurtosis": float(_kurtosis(r, fisher=False, bias=False)) if n > 3 and sd > 1e-15 else 3.0,
        "hit_rate": float(np.mean(r > 0)),
        "total_return": float(np.prod(1.0 + r) - 1.0),
        "n_obs": int(n),
    }
