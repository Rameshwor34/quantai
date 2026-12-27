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

from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np
import pandas as pd

from quantai.backtest.costs import CostModel
from quantai.backtest.metrics import _dated_support, reconciled_summary, summarize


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
    missing_held_by_date: pd.Series | None = None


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
    missing_by_date = np.zeros(n, dtype=int)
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
        missing_by_date[t] = n_missing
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
        missing_held_by_date=pd.Series(missing_by_date, index=idx, name="missing_held"),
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


def _financial_reference_support(
    idx, *, benchmark_returns, benchmark_coverage, risk_free_returns, returns_basis,
    benchmark_basis, benchmark_source, benchmark_currency, risk_free_currency, currency,
):
    """Shared strict reference admission for both offline finance replay lanes."""
    if not isinstance(benchmark_source, str) or not benchmark_source.strip():
        raise ValueError("external benchmark source must be specified")
    if returns_basis != "total_return" or benchmark_basis != "total_return":
        raise ValueError("strategy and benchmark must use declared total-return inputs")
    if benchmark_currency != currency or risk_free_currency != currency:
        raise ValueError("benchmark and risk-free currency must match the strategy currency")
    _, bench_support = _dated_support(benchmark_returns, idx, "benchmark")
    if bench_support["admitted"] != len(idx):
        raise ValueError("benchmark returns must cover every evaluation date without missing or rejected values")
    if (benchmark_returns.reindex(idx).iloc[:-1] == -1).any():
        raise ValueError("benchmark returns after complete capital loss are not a cashflow-free path")
    if not isinstance(benchmark_coverage, pd.Series) or not benchmark_coverage.index.equals(idx):
        raise ValueError("benchmark eligible-weight coverage must align with every evaluation date")
    coverage = benchmark_coverage.to_numpy(dtype=float)
    if not np.isfinite(coverage).all() or not np.equal(coverage, 1.0).all():
        raise ValueError("benchmark eligible-weight coverage is incomplete or invalid")
    _, rf_support = _dated_support(risk_free_returns, idx, "risk-free returns")
    # Fail before calculating a headline if the reference leaves any period out.
    if rf_support["admitted"] != len(idx):
        raise ValueError("risk-free returns must cover every evaluation date without missing or rejected values")
    return bench_support, coverage


def run_financial_backtest(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    *,
    benchmark_returns: pd.Series,
    benchmark_coverage: pd.Series,
    risk_free_returns: pd.Series,
    returns_basis: str,
    benchmark_basis: str,
    benchmark_source: str,
    benchmark_currency: str,
    risk_free_source: str,
    risk_free_currency: str,
    currency: str,
    sampling: str,
    periods_per_year: float,
    initial_valuation_time: pd.Timestamp,
    cost_model: CostModel,
    sigma: pd.DataFrame | None = None,
    adv: pd.DataFrame | None = None,
    tail_alpha: float = 0.95,
    downside_target_return: float = 0.0,
    regular_periods: bool = False,
    hac_lag: int | None = None,
) -> BacktestResult:
    """Strict, research-only replay on explicitly declared matched reference data.

    Weights define the supplied evaluation calendar (including the one-bar
    initial cash period). The benchmark must be a separately supplied
    point-in-time, total-return reference with full eligible-weight coverage
    on each date; the caller is responsible for establishing these claims.
    No synthetic equal-weight substitute, missing held-return imputation, or
    implicit impact omission is admitted. The risk-free series is for metric
    subtraction only, not simulated interest on cash or financing.
    """
    _validate_frame(weights, "weights")
    idx = weights.index
    if not isinstance(idx, pd.DatetimeIndex):
        raise ValueError("financial audit requires a declared dated evaluation calendar")
    bench_support, coverage = _financial_reference_support(
        idx, benchmark_returns=benchmark_returns, benchmark_coverage=benchmark_coverage, risk_free_returns=risk_free_returns,
        returns_basis=returns_basis, benchmark_basis=benchmark_basis, benchmark_source=benchmark_source,
        benchmark_currency=benchmark_currency, risk_free_currency=risk_free_currency, currency=currency,
    )
    strict_cost = replace(cost_model, require_impact_inputs=True)
    out = run_backtest(weights, returns, strict_cost, sigma=sigma, adv=adv,
                       benchmark_returns=benchmark_returns, periods_per_year=periods_per_year,
                       eval_start=idx[0], missing_returns="raise_held")
    if not all(np.isfinite(curve.to_numpy()).all() for curve in (out.equity_gross, out.equity_net, out.equity_benchmark)):
        raise ValueError("non-finite cumulative NAV; replay cannot report a matched path")
    if (out.equity_benchmark.iloc[:-1] <= 0).any():
        raise ValueError("benchmark returns after complete capital loss are not a cashflow-free path")
    kwargs = dict(expected_dates=idx, risk_free_returns=risk_free_returns, currency=currency,
                  sampling=sampling, risk_free_source=risk_free_source, risk_free_currency=risk_free_currency,
                  periods_per_year=periods_per_year,
                  initial_valuation_time=initial_valuation_time, tail_alpha=tail_alpha,
                  downside_target_return=downside_target_return, regular_periods=regular_periods, hac_lag=hac_lag)
    raw_panel = returns.reindex(index=idx, columns=weights.columns).to_numpy(dtype=float)
    out.metrics = {
        "profile": "financial-audit-v1", "scope": "offline research only; no claim of commercial clearance or executable fills",
        "gross": reconciled_summary(out.gross_returns, **kwargs),
        "net": reconciled_summary(out.net_returns, **kwargs),
        "benchmark": reconciled_summary(out.benchmark_returns, **kwargs),
        "returns_basis": returns_basis, "benchmark_basis": benchmark_basis,
        "benchmark_source": benchmark_source, "benchmark_currency": benchmark_currency, "benchmark_support": bench_support,
        "benchmark_min_eligible_weight_coverage": float(coverage.min()),
        "missing_returns_policy": "raise_held", "missing_held_asset_observations": 0,
        "asset_panel_cells": int(raw_panel.size), "missing_unheld_asset_cells": int(np.isnan(raw_panel).sum()),
        "cost_model": strict_cost.to_dict(), "cost_fraction_sum": float(out.costs.sum()),
        "cost_fraction_sum_definition": "sum of per-period assumed portfolio-value fractions, not dollars",
        "gross_traded_weight_mean": float(out.turnover.mean()),
        "gross_traded_weight_definition": "mean sum of absolute traded weight changes against drifted holdings per date",
    }
    return out
