"""Vectorised cross-sectional backtest engine.

Timeline convention (one-bar delay):
- ``weights.loc[t]`` is the target portfolio decided with information up to and including t.
- It becomes the held portfolio at the start of period t+1 and earns ``returns.loc[t+1]``.
- A row of ``weights`` that is all-NaN means "hold the drifted portfolio" (no trade).
- Trading cost at period t is paid on ``delta_w[t] = target[t] - drifted_holdings[t]``:
      cost_t = sum_i |dw_i| * (fee + half_spread_i + kappa * sigma_i * sqrt(|dw_i| * Capital / ADV_i))
  with sigma and adv supplied as causal (known before the trade).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

from quantai.backtest.costs import CostModel
from quantai.backtest.metrics import summarize


@dataclass
class BacktestResult:
    gross_returns: pd.Series
    net_returns: pd.Series
    costs: pd.Series
    turnover: pd.Series
    weights: pd.DataFrame
    equity_gross: pd.Series
    equity_net: pd.Series
    benchmark_returns: pd.Series
    equity_benchmark: pd.Series
    metrics: dict = field(default_factory=dict)
    periods_per_year: float = 252.0


def _validate_frame(frame: pd.DataFrame, label: str) -> None:
    if frame.empty or not frame.index.is_unique or not frame.columns.is_unique:
        raise ValueError(f'{label} must be nonempty with unique dates and assets')
    if not frame.index.is_monotonic_increasing or frame.index.hasnans or frame.columns.hasnans:
        raise ValueError(f'{label} labels must be present and dates must be ordered')


def _align_frame(frame: pd.DataFrame, label: str, idx: pd.Index, cols: list) -> pd.DataFrame:
    _validate_frame(frame, label)
    if not idx.isin(frame.index).all() or not pd.Index(cols).isin(frame.columns).all():
        raise ValueError(f'{label} is missing trading dates or assets')
    return frame.reindex(index=idx, columns=cols).astype(float)


def run_backtest(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    cost_model: CostModel | None = None,
    sigma: pd.DataFrame | None = None,
    adv: pd.DataFrame | None = None,
    benchmark_returns: pd.Series | None = None,
    periods_per_year: float = 252.0,
    eval_start: pd.Timestamp | str | None = None,
    *,
    missing_returns: Literal["zero", "raise_held"] = "zero",
) -> BacktestResult:
    """Run the backtest on the weights frame.

    Missing observations are not missing axis labels: absent dates/assets raise.
    NaN returns use the legacy zero-return assumption by default, but the number
    of missing held-asset observations is reported. For stricter research runs
    choose raise_held to reject missing returns on positions actually held.
    """
    if cost_model is None:
        cost_model = CostModel.zero()
    _validate_frame(weights, "weights")
    if not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive and finite")
    if missing_returns not in {"zero", "raise_held"}:
        raise ValueError("unknown missing_returns policy")
    idx = weights.index
    cols = list(weights.columns)
    raw_returns = _align_frame(returns, "returns", idx, cols)
    missing = raw_returns.isna().to_numpy()
    rets = raw_returns.fillna(0.0)
    w = weights.astype(float)
    if np.isinf(w.to_numpy()).any() or np.isinf(rets.to_numpy()).any():
        raise ValueError("weights and returns must not contain infinity")
    if (rets.to_numpy() < -1.0).any():
        raise ValueError("asset simple return is below -100%")
    sig_np = (
        _align_frame(sigma, "sigma", idx, cols).to_numpy(dtype=float)
        if sigma is not None
        else None
    )
    adv_np = (
        _align_frame(adv, "adv", idx, cols).to_numpy(dtype=float)
        if adv is not None
        else None
    )

    # One-bar delay: weights decided at t-1 are the target applied at t.
    target_full = w.shift(1)
    r_np = rets.to_numpy(dtype=float)
    t_np = target_full.to_numpy(dtype=float)
    n, m = r_np.shape

    holdings = np.zeros(m)
    gross = np.zeros(n)
    costs = np.zeros(n)
    turns = np.zeros(n)
    eff = np.zeros((n, m))
    first_trade = None
    missing_held = 0
    for t in range(n):
        tg = t_np[t]
        r_t = r_np[t]
        if not np.all(np.isnan(tg)):
            target = np.nan_to_num(tg, nan=0.0)
            dw = target - holdings
            c = cost_model.cost_for_trade(
                dw,
                None if sig_np is None else sig_np[t],
                None if adv_np is None else adv_np[t],
            )
            if first_trade is None and np.abs(dw).sum() > 0:
                first_trade = t
            holdings = target
            costs[t] = c
            turns[t] = float(np.abs(dw).sum())
        else:
            costs[t] = 0.0
            turns[t] = 0.0
        n_missing = int(np.count_nonzero(missing[t] & (holdings != 0.0)))
        missing_held += n_missing
        if n_missing and missing_returns == "raise_held":
            raise ValueError(f"missing return for held asset on {idx[t]}")
        g = float(np.dot(holdings, r_t))
        gross[t] = g
        denom = 1.0 + g
        if not np.isfinite(g) or denom <= 0 or 1.0 + g - costs[t] <= 0:
            raise ValueError(f"nonpositive portfolio equity on {idx[t]}; backtest insolvent")
        holdings = holdings * (1.0 + r_t) / denom
        eff[t] = holdings

    net = gross - costs
    gross_s = pd.Series(gross, index=idx, name="gross")
    net_s = pd.Series(net, index=idx, name="net")
    cost_s = pd.Series(costs, index=idx, name="cost")
    turn_s = pd.Series(turns, index=idx, name="turnover")
    eq_g = (1.0 + gross_s).cumprod()
    eq_n = (1.0 + net_s).cumprod()

    if benchmark_returns is None:
        bench = rets.mean(axis=1)
        bench.name = "benchmark"
    else:
        if not benchmark_returns.index.is_unique or not idx.isin(benchmark_returns.index).all():
            raise ValueError("benchmark is missing trading dates or has duplicate dates")
        bench = benchmark_returns.reindex(idx).astype(float).fillna(0.0)
        if np.isinf(bench.to_numpy()).any() or (bench < -1.0).any():
            raise ValueError("invalid benchmark simple return")
        bench.name = "benchmark"
    eq_b = (1.0 + bench).cumprod()

    start = idx[first_trade] if first_trade is not None else idx[0]
    if eval_start is not None:
        start = pd.Timestamp(eval_start)
        if pd.isna(start) or not (idx >= start).any():
            raise ValueError("evaluation window has no observations")
    metrics = summarize(net_s.loc[start:], periods_per_year=periods_per_year)
    metrics["gross_sharpe"] = float(summarize(gross_s.loc[start:], periods_per_year=periods_per_year)["sharpe"])
    metrics["total_cost"] = float(cost_s.loc[start:].sum())
    metrics["avg_turnover"] = float(turn_s.loc[start:].mean())
    metrics["benchmark_sharpe"] = float(summarize(bench.loc[start:], periods_per_year=periods_per_year)["sharpe"])
    metrics["missing_held_asset_observations"] = missing_held
    metrics["missing_returns_policy"] = missing_returns

    return BacktestResult(
        gross_returns=gross_s,
        net_returns=net_s,
        costs=cost_s,
        turnover=turn_s,
        weights=pd.DataFrame(eff, index=idx, columns=cols),
        equity_gross=eq_g,
        equity_net=eq_n,
        benchmark_returns=bench,
        equity_benchmark=eq_b,
        metrics=metrics,
        periods_per_year=float(periods_per_year),
    )


def buy_and_hold_weights(active_first_row: pd.Series, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Entry weights on the first row, hold afterwards (all-NaN rows mean no trade)."""
    w = pd.DataFrame(np.nan, index=index, columns=active_first_row.index)
    w.iloc[0] = active_first_row.reindex(w.columns).fillna(0.0).to_numpy()
    return w


def equal_weight_weights(
    active: pd.DataFrame,
    rebalance: str = "ME",
) -> pd.DataFrame:
    """1/N over active assets on each period's first available bar.

    This preserves the existing calendar convention. An observed row with no
    active assets is an explicit cash target, not an all-NaN hold instruction.
    """
    idx = active.index
    dates = pd.Series(idx, index=idx)
    group = dates.dt.to_period("M" if rebalance.upper() in {"M", "ME", "M_END"} else rebalance)
    is_rebal = group != group.shift(1)
    first_valid = active.notna().any(axis=1)
    is_rebal = is_rebal & first_valid
    counts = active.gt(0).sum(axis=1).replace(0, np.nan)
    w = active.gt(0).astype(float).div(counts, axis=0).fillna(0.0)
    w.loc[~is_rebal] = np.nan
    return w
