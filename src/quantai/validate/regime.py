"""Regime-dependence controls: yearly breakdown and high/low volatility regimes.

Threat answered (guide, "Threats to validity"): *one bull market explains the result*.
Control: break the net return series down by calendar year, and by market-volatility regime.

The volatility regime at bar t is decided from market returns strictly **before** t:
trailing realised volatility over ``window`` bars ending at t-1, compared with the expanding
median of that same trailing volatility (also known at t-1). Deleting later rows never changes an
earlier label (see ``tests/test_regime.py``), so the split cannot leak the future.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from quantai.backtest.metrics import annual_volatility, max_drawdown, sharpe

HIGH = "high"
LOW = "low"
WARMUP = "warmup"


def _as_series(returns: pd.Series | np.ndarray, index: pd.Index | None = None) -> pd.Series:
    if isinstance(returns, pd.Series):
        s = returns.astype(float)
    else:
        s = pd.Series(np.asarray(returns, dtype=float), index=index)
    if not isinstance(s.index, pd.DatetimeIndex):
        s.index = pd.to_datetime(s.index)
    if not s.index.is_unique or s.index.hasnans:
        raise ValueError("regime series requires unique valid dates")
    if np.isinf(s.to_numpy()).any():
        raise ValueError("observed returns must be finite")
    return s.sort_index()


def period_stats(returns: pd.Series | np.ndarray, periods_per_year: float) -> dict[str, float | int]:
    """Summary of one slice of a return series (finite values only)."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    n = int(len(r))
    if n == 0:
        return {"n_obs": 0, "total_return": 0.0, "mean_annual": 0.0, "sharpe": 0.0,
                "annual_volatility": 0.0, "max_drawdown": 0.0}
    return {
        "n_obs": n,
        "total_return": float(np.prod(1.0 + r) - 1.0),
        "mean_annual": float(r.mean() * periods_per_year),
        "sharpe": sharpe(r, periods_per_year),
        "annual_volatility": annual_volatility(r, periods_per_year),
        "max_drawdown": max_drawdown(r),
    }


def yearly_breakdown(
    returns: pd.Series,
    periods_per_year: float = 252.0,
    *,
    min_obs: int = 10,
) -> list[dict[str, Any]]:
    """Per-calendar-year statistics. Years with fewer than ``min_obs`` bars are marked partial."""
    s = _as_series(returns).dropna()
    if s.empty:
        return []
    full_year_obs = periods_per_year * 0.9
    out: list[dict[str, Any]] = []
    for year, chunk in s.groupby(s.index.year):
        stats = period_stats(chunk.to_numpy(), periods_per_year)
        stats["year"] = int(year)
        stats["start"] = chunk.index[0].date().isoformat()
        stats["end"] = chunk.index[-1].date().isoformat()
        stats["partial"] = bool(len(chunk) < full_year_obs)
        stats["too_short"] = bool(len(chunk) < min_obs)
        out.append(stats)
    return out


def trailing_volatility(market_returns: pd.Series, window: int) -> pd.Series:
    """Realised volatility over the ``window`` bars ending at t-1 (no bar t information)."""
    if window < 2:
        raise ValueError("window must be >= 2")
    s = _as_series(market_returns)
    return s.rolling(window, min_periods=window).std(ddof=1).shift(1)


def volatility_regimes(
    market_returns: pd.Series,
    *,
    window: int = 21,
    min_history: int | None = None,
) -> pd.Series:
    """Label each bar ``high`` / ``low`` / ``warmup`` using only data before that bar.

    high: trailing vol (ending t-1) above the expanding median of trailing vol up to t-1.
    warmup: fewer than ``min_history`` trailing-vol observations available (default ``2 * window``).
    """
    s = _as_series(market_returns)
    min_hist = int(min_history if min_history is not None else 2 * window)
    if min_hist < 1:
        raise ValueError("min_history must be >= 1")
    vol = trailing_volatility(s, window)
    # Threshold known at t: median of the trailing-vol values already observed (they end at t-1).
    threshold = vol.expanding(min_periods=min_hist).median()
    labels = pd.Series(WARMUP, index=s.index, dtype=object)
    ready = threshold.notna() & vol.notna()
    labels[ready & (vol > threshold)] = HIGH
    labels[ready & (vol <= threshold)] = LOW
    return labels


def regime_breakdown(
    strategy_returns: pd.Series,
    regimes: pd.Series,
    periods_per_year: float = 252.0,
) -> dict[str, Any]:
    """Statistics of the strategy inside each volatility regime, plus the high - low Sharpe gap."""
    s = _as_series(strategy_returns)
    if not regimes.index.is_unique:
        raise ValueError("duplicate regime labels")
    if not regimes.dropna().isin([HIGH, LOW, WARMUP]).all():
        raise ValueError("unknown regime label")
    lab = regimes.reindex(s.index)
    out: dict[str, Any] = {}
    for name in (HIGH, LOW):
        out[name] = period_stats(s[lab == name].to_numpy(), periods_per_year)
    out["warmup_obs"] = int((lab == WARMUP).sum())
    out["unlabelled_obs"] = int(lab.isna().sum())
    n_high, n_low = out[HIGH]["n_obs"], out[LOW]["n_obs"]
    out["share_high"] = float(n_high / (n_high + n_low)) if (n_high + n_low) else 0.0
    out["sharpe_gap_high_minus_low"] = float(out[HIGH]["sharpe"] - out[LOW]["sharpe"])
    return out


def regime_report(
    strategy_returns: pd.Series,
    market_returns: pd.Series,
    periods_per_year: float = 252.0,
    *,
    window: int = 21,
    min_history: int | None = None,
) -> dict[str, Any]:
    """Yearly breakdown + volatility-regime breakdown for one net return series."""
    s = _as_series(strategy_returns).dropna()
    m = _as_series(market_returns)
    years = yearly_breakdown(s, periods_per_year)
    regimes = volatility_regimes(m, window=window, min_history=min_history)
    full_years = [y for y in years if not y["too_short"]]
    positive = [y for y in full_years if y["sharpe"] > 0]
    return {
        "overall": period_stats(s.to_numpy(), periods_per_year),
        "years": years,
        "share_years_positive": float(len(positive) / len(full_years)) if full_years else 0.0,
        "worst_year": min(full_years, key=lambda y: y["sharpe"])["year"] if full_years else None,
        "best_year": max(full_years, key=lambda y: y["sharpe"])["year"] if full_years else None,
        "volatility": regime_breakdown(s, regimes, periods_per_year),
        "window": int(window),
        "periods_per_year": float(periods_per_year),
    }
