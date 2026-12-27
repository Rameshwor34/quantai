"""Exploratory, cash-funded long-only execution simulator.

Separate from the registered backtest. Signals, eligibility, ADV and daily sigma
at t are information available at the end of bar t; fills occur before returns
of t+1. Orders expire after that bar. Dollar ADV is an estimated daily capacity,
not a guarantee of execution. No broker or market connection.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
import pandas as pd

from quantai.backtest.engine import _validate_frame


@dataclass(frozen=True)
class ExecutionPolicy:
    initial_cash: float = 1_000_000.0
    participation_limit: float = 0.1
    turnover_limit: float = 1.0
    fee_bps: float = 1.0
    half_spread_bps: float = 2.0
    impact_kappa: float = 0.1
    missing_mark: Literal["raise", "stale"] = "raise"

    def __post_init__(self) -> None:
        vals = (self.initial_cash, self.participation_limit, self.turnover_limit,
                self.fee_bps, self.half_spread_bps, self.impact_kappa)
        if not np.isfinite(vals).all() or self.initial_cash <= 0:
            raise ValueError("finite execution policy and positive capital required")
        if not 0 <= self.participation_limit <= 1 or not 0 <= self.turnover_limit <= 2:
            raise ValueError("participation must be in [0,1] and turnover in [0,2]")
        if min(vals[3:]) < 0 or self.missing_mark not in {"raise", "stale"}:
            raise ValueError("invalid costs or missing-mark policy")


@dataclass
class ExecutionResult:
    ledger: pd.DataFrame
    requested_dollars: pd.DataFrame
    filled_dollars: pd.DataFrame
    ending_positions: pd.DataFrame


def _admit(frame: pd.DataFrame, name: str, target: pd.DataFrame) -> np.ndarray:
    _validate_frame(frame, name)
    if not frame.index.equals(target.index) or not frame.columns.equals(target.columns):
        raise ValueError(f"{name} must have identical ordered dates and assets")
    return frame.to_numpy(dtype=float)


def _fees(fill: np.ndarray, adv: np.ndarray, sigma: np.ndarray, policy: ExecutionPolicy) -> tuple[float, float, float]:
    volume = np.abs(fill)
    traded = volume > 0
    if ((adv[traded] <= 0) | ~np.isfinite(adv[traded]) | ~np.isfinite(sigma[traded]) | (sigma[traded] < 0)).any():
        raise ValueError("a fill needs valid causal ADV and volatility")
    fee = volume.sum() * policy.fee_bps / 1e4
    spread = volume.sum() * policy.half_spread_bps / 1e4
    impact = (volume[traded] * policy.impact_kappa * sigma[traded] * np.sqrt(volume[traded]/adv[traded])).sum()
    return float(fee), float(spread), float(impact)


def simulate_execution(
    targets: pd.DataFrame,
    returns: pd.DataFrame,
    adv: pd.DataFrame,
    sigma: pd.DataFrame,
    eligible: pd.DataFrame,
    policy: ExecutionPolicy = ExecutionPolicy(),
    *, free_cash_returns: pd.Series | None = None,
) -> ExecutionResult:
    """Dollar-ledger simulation with capped fills and causal one-bar decisions.

    Explicit schedule: all-NaN target = no order; partial-NaN target is invalid.
    Ineligible assets cannot trade (including sale), so accepted exits may be
    delayed. Missing returns are either rejected after fills or marked stale;
    they never influence that same bar's execution decision.
    """
    _validate_frame(targets, "targets")
    if not isinstance(targets.index, pd.DatetimeIndex):
        raise ValueError("execution requires a date calendar")
    w = targets.to_numpy(dtype=float)
    r = _admit(returns, "returns", targets)
    a = _admit(adv, "adv", targets)
    s = _admit(sigma, "sigma", targets)
    _admit(eligible, "eligibility", targets)
    if not eligible.isin([True, False]).to_numpy().all():
        raise ValueError("eligibility must be explicitly known")
    e = eligible.to_numpy(dtype=bool)
    active = ~np.isnan(w).all(axis=1)
    if not np.isfinite(w[active]).all() or (w[active] < 0).any() or (w[active].sum(axis=1) > 1+1e-12).any():
        raise ValueError("fully specified long-only targets must sum to at most one")
    if np.isinf(r).any() or (r < -1).any():
        raise ValueError("invalid simple return")
    if np.isinf(a).any() or np.isinf(s).any() or (a < 0).any() or (s < 0).any():
        raise ValueError("invalid ADV or volatility")
    n, m = w.shape
    if free_cash_returns is not None:
        if not isinstance(free_cash_returns, pd.Series) or not free_cash_returns.index.equals(targets.index):
            raise ValueError("free cash returns must match the complete replay calendar")
        accrued_rates = free_cash_returns.to_numpy(dtype=float)
        if not np.isfinite(accrued_rates).all() or (accrued_rates <= -1).any():
            raise ValueError("free cash returns must be finite and greater than -100%")
    requests = np.zeros((n, m))
    fills = np.zeros((n, m))
    ending = np.zeros((n, m))
    pos = np.zeros(m)
    cash = float(policy.initial_cash)
    rows = []
    for t in range(n):
        start_nav = cash + pos.sum()
        if not np.isfinite(start_nav) or start_nav <= 0:
            raise ValueError("portfolio insolvent")
        requested = np.zeros(m)
        fill = np.zeros(m)
        fee = spread = impact = 0.0
        if t and active[t-1]:
            requested = w[t-1]*start_nav-pos
            prev_adv, prev_sigma = a[t-1], s[t-1]
            can_trade = e[t-1] & np.isfinite(prev_adv) & (prev_adv > 0) & np.isfinite(prev_sigma)
            cap = np.where(can_trade, prev_adv * policy.participation_limit, 0.0)
            fill = np.clip(requested, -cap, cap)
            gross_dollars = np.abs(fill).sum()
            if gross_dollars > policy.turnover_limit*start_nav:
                fill *= policy.turnover_limit*start_nav/gross_dollars
            sell = np.minimum(fill, 0.0)
            buy = np.maximum(fill, 0.0)
            # Sales finance buys and expenses. Independent buy scaling preserves
            # proportional cash-constrained instructions without hidden leverage.
            def available_after(scale: float, sell=sell, buy=buy, cash=cash, prev_adv=prev_adv, prev_sigma=prev_sigma) -> float:
                trade = sell+scale*buy
                return cash-trade.sum()-sum(_fees(trade, prev_adv, prev_sigma, policy))
            if available_after(0.0) < -1e-8:
                # Even sale proceeds cannot cover the configured fees.
                raise ValueError("sales cannot fund execution costs")
            if available_after(1.0) < 0:
                lo, hi = 0.0, 1.0
                for _ in range(52):
                    mid = (lo+hi)/2
                    if available_after(mid) >= 0:
                        lo = mid
                    else:
                        hi = mid
                fill = sell+lo*buy
            fee, spread, impact = _fees(fill, prev_adv, prev_sigma, policy)
        total_cost = fee+spread+impact
        pos = pos + fill
        cash = cash-fill.sum()-total_cost
        missing_held = np.isnan(r[t]) & (pos > 1e-10)
        stale_value = float(pos[missing_held].sum())
        if missing_held.any() and policy.missing_mark == "raise":
            raise ValueError(f"missing held return at {targets.index[t]}")
        pnl = float(pos @ np.nan_to_num(r[t], nan=0.0))
        pos *= 1+np.nan_to_num(r[t], nan=0.0)
        # Interest applies only to spendable cash remaining after fills and
        # modeled fees, never risky notional, reserved cash or collateral.
        if free_cash_returns is not None:
            cash_interest = max(cash, 0.) * accrued_rates[t]
            cash += cash_interest
        nav = cash+pos.sum()
        if not np.isfinite(nav) or nav <= 0 or cash < -1e-7 or (pos < -1e-7).any():
            raise ValueError("portfolio violates solvency or cash-funded constraint")
        requests[t], fills[t], ending[t] = requested, fill, pos
        rows.append({
            "start_nav": start_nav, "end_nav": nav, "cash": cash, "market_pnl": pnl,
            "fees": fee, "spread": spread, "impact": impact, "total_cost": total_cost,
            "requested_notional": float(np.abs(requested).sum()),
            "filled_notional": float(np.abs(fill).sum()),
            "unfilled_notional": float(np.abs(requested-fill).sum()),
            "turnover": float(np.abs(fill).sum()/start_nav),
            "net_return": float(nav/start_nav-1),
            "stale_mark_value": stale_value,
            "stale_positions": int(missing_held.sum()),
            **({"cash_interest": float(cash_interest)} if free_cash_returns is not None else {}),
        })
    ledger = pd.DataFrame(rows, index=targets.index)
    return ExecutionResult(ledger, pd.DataFrame(requests, index=targets.index, columns=targets.columns),
                           pd.DataFrame(fills, index=targets.index, columns=targets.columns),
                           pd.DataFrame(ending, index=targets.index, columns=targets.columns))


def reconcile_execution(result: ExecutionResult, *, tolerance: float = 1e-7) -> dict:
    """Independent accounting identity checks, returned as dollar residuals."""
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("positive finite tolerance required")
    ledger = result.ledger
    residuals = {
        "wealth": ledger.end_nav-ledger.start_nav-ledger.market_pnl-ledger.get("cash_interest", 0.)+ledger.total_cost,
        "cash_positions": ledger.end_nav-ledger.cash-result.ending_positions.sum(axis=1),
        "cost_components": ledger.total_cost-ledger.fees-ledger.spread-ledger.impact,
        "filled_turnover": ledger.filled_notional-ledger.start_nav*ledger.turnover,
        "order_accounting": ledger.requested_notional-ledger.filled_notional-ledger.unfilled_notional,
        "positions": ledger.filled_notional-result.filled_dollars.abs().sum(axis=1),
    }
    maxima = {name: float(values.abs().max()) for name, values in residuals.items()}
    return {"max_absolute_residuals": maxima, "passes": all(v <= tolerance for v in maxima.values())}


def execution_sensitivity(
    targets: pd.DataFrame, returns: pd.DataFrame, adv: pd.DataFrame, sigma: pd.DataFrame,
    eligible: pd.DataFrame, policy: ExecutionPolicy, *, participation_limits: list[float],
) -> list[dict]:
    """Full preselected participation grid, identical inputs, independent cash paths."""
    if not participation_limits or len(set(participation_limits)) != len(participation_limits):
        raise ValueError("specify unique participation limits")
    rows = []
    for limit in sorted(participation_limits):
        result = simulate_execution(targets, returns, adv, sigma, eligible, replace(policy, participation_limit=limit))
        ledger = result.ledger
        rows.append({
            "participation_limit": limit, "terminal_nav": float(ledger.end_nav.iloc[-1]),
            "cost": float(ledger.total_cost.sum()), "impact": float(ledger.impact.sum()),
            "filled_notional": float(ledger.filled_notional.sum()),
            "unfilled_notional": float(ledger.unfilled_notional.sum()),
            "reconciles": reconcile_execution(result)["passes"],
        })
    return rows
