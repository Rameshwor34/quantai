"""Reproducible exploratory execution study on pinned synthetic return panels.

These are synthetic returns of aggregates, not observed securities or execution
prices. ADV is a hypothetical fixed notional, sigma a trailing synthetic-return
estimate. No result is a market capacity estimate or a registered hypothesis.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.execution import (
    ExecutionPolicy,
    ExecutionResult,
    reconcile_execution,
    simulate_execution,
)

PANEL_SHA256 = {
    "crypto_majors": "f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9",
    "equity_sectors": "94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c",
    "multi_asset": "9dfc09efc7759e42fec3b4a77ff336715d6dc1b23e56ffd1ced1d6ba7efac70c",
}
POLICIES = ("equal_weight", "inverse_volatility")
PARTICIPATION_LIMITS = (0.02, 0.10, 0.25)
INITIAL_CASH = 1_000_000.0
HYPOTHETICAL_ADV = 1_000_000.0
LOOKBACK = 21
REBALANCE = 21
VOL_FLOOR = 0.001


def load_pinned_panel(directory: Path, panel_id: str) -> tuple[pd.DataFrame, float]:
    """Accept only exact bytes of the three committed synthetic panels."""
    if panel_id not in PANEL_SHA256:
        raise ValueError("unknown synthetic panel")
    raw = (directory / f"{panel_id}.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PANEL_SHA256[panel_id]:
        raise ValueError("synthetic panel digest mismatch")
    payload = json.loads(raw)
    assets = payload["assets"]
    dates = pd.to_datetime(payload["dates"])
    if payload["id"] != panel_id or len(set(assets)) != len(assets):
        raise ValueError("panel identity or assets mismatch")
    if not dates.is_unique or not dates.is_monotonic_increasing or dates.hasnans:
        raise ValueError("panel calendar invalid")
    if set(payload["returns"]) != set(assets):
        raise ValueError("panel asset returns mismatch")
    returns = pd.DataFrame(payload["returns"], index=dates, columns=assets, dtype=float)
    if len(returns) != payload["n_obs"] or not np.isfinite(returns.to_numpy()).all() or (returns < -1).any().any():
        raise ValueError("invalid synthetic returns")
    return returns, float(payload["periods_per_year"])


def build_inputs(returns: pd.DataFrame, strategy: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build equal or inverse-vol targets on a fixed ordinal calendar.

    Decision t first observes returns at t; execution simulator only applies
    decisions and liquidity inputs at t+1. Both strategies use the same warmup
    and decision dates; a row with missing trailing history is ineligible.
    """
    if strategy not in POLICIES:
        raise ValueError("unknown preselected target policy")
    if not returns.index.is_unique or not returns.index.is_monotonic_increasing:
        raise ValueError("ordered unique dates required")
    sigma = returns.rolling(LOOKBACK, min_periods=LOOKBACK).std(ddof=1)
    eligible = sigma.notna() & np.isfinite(sigma)
    sigma = sigma.clip(lower=VOL_FLOOR)
    adv = pd.DataFrame(HYPOTHETICAL_ADV, index=returns.index, columns=returns.columns)
    targets = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    for t in range(LOOKBACK-1, len(returns), REBALANCE):
        member = eligible.iloc[t].to_numpy()
        scores = member.astype(float)
        if strategy == "inverse_volatility":
            scores[member] /= sigma.iloc[t].to_numpy()[member]
        targets.iloc[t] = scores / scores.sum() if scores.sum() else 0.0
    return targets, adv, sigma, eligible


def aggregate_execution(result: ExecutionResult, adv: pd.DataFrame, policy: ExecutionPolicy) -> dict:
    """Aggregate-only record: binding witnesses, dollar attribution and stale exposures.

    cap_hit counts realised fills at cap; requests_above_cap counts requested
    assets exceeding it, even if another constraint further reduced the fill.
    Cash-budget and global-turnover binding are observed end-state witnesses,
    not an attribution of every unfilled dollar to one unique constraint.
    """
    ledger = result.ledger
    requested = result.requested_dollars.abs()
    filled = result.filled_dollars.abs()
    cap = adv.shift(1)*policy.participation_limit
    nonzero = requested > 1e-8
    order_n = int(nonzero.to_numpy().sum())
    cap_hit = nonzero & (filled > 0) & np.isclose(filled, cap, rtol=1e-8, atol=1e-7)
    exceeded = nonzero & (requested > cap+1e-7)
    active = ledger.requested_notional > 1e-8
    n_order_bars = int(active.sum())
    turn_hit = active & np.isclose(ledger.turnover, policy.turnover_limit, atol=1e-9)
    cash_hit = active & (ledger.cash < 1e-7)
    total_cost = float(ledger.total_cost.sum())
    market_pnl = float(ledger.market_pnl.sum())
    terminal_nav = float(ledger.end_nav.iloc[-1])
    interest = float(ledger.cash_interest.sum()) if "cash_interest" in ledger else 0.
    return {
        "observations": len(ledger), "order_bars": n_order_bars, "requested_asset_orders": order_n,
        "participation_cap_hit_count": int(cap_hit.to_numpy().sum()),
        "participation_cap_hit_rate": float(cap_hit.to_numpy().sum()/order_n) if order_n else 0.0,
        "requests_above_participation_cap": int(exceeded.to_numpy().sum()),
        "turnover_cap_hit_bars": int(turn_hit.sum()),
        "turnover_cap_hit_rate": float(turn_hit.sum()/n_order_bars) if n_order_bars else 0.0,
        "cash_budget_hit_bars": int(cash_hit.sum()),
        "cash_budget_hit_rate": float(cash_hit.sum()/n_order_bars) if n_order_bars else 0.0,
        "requested_notional": float(ledger.requested_notional.sum()),
        "filled_notional": float(ledger.filled_notional.sum()),
        "unfilled_notional": float(ledger.unfilled_notional.sum()),
        "mean_turnover_per_bar": float(ledger.turnover.mean()),
        "fees": float(ledger.fees.sum()), "spread": float(ledger.spread.sum()),
        "impact": float(ledger.impact.sum()), "total_cost": total_cost,
        "market_pnl": market_pnl, "terminal_nav": terminal_nav,
        "stale_positions": int(ledger.stale_positions.sum()),
        "stale_mark_value_bar_sum": float(ledger.stale_mark_value.sum()),
        "net_pnl_identity_error": terminal_nav-policy.initial_cash-market_pnl-interest+total_cost,
        **({"cash_interest": interest} if "cash_interest" in ledger else {}),
        "reconciliation": reconcile_execution(result, tolerance=1e-6),
    }


def aligned_attribution(a: ExecutionResult, b: ExecutionResult) -> dict:
    """Strategy A minus B; exact additive terminal-NAV bridge on same calendar."""
    x, y = a.ledger, b.ledger
    if not x.index.equals(y.index) or x.start_nav.iloc[0] != y.start_nav.iloc[0]:
        raise ValueError("attribution requires identical calendar and initial cash")
    nav_delta = float(x.end_nav.iloc[-1]-y.end_nav.iloc[-1])
    pnl_delta = float((x.market_pnl-y.market_pnl).sum())
    cost_delta = float((x.total_cost-y.total_cost).sum())
    if ("cash_interest" in x) != ("cash_interest" in y):
        raise ValueError("paired execution paths must use the same cash-interest scope")
    cash_delta = float((x.cash_interest-y.cash_interest).sum()) if "cash_interest" in x else 0.
    return {
        "nav_delta": nav_delta, "market_pnl_delta": pnl_delta, "cost_delta": cost_delta,
        "filled_notional_delta": float((x.filled_notional-y.filled_notional).sum()),
        "mean_turnover_delta": float((x.turnover-y.turnover).mean()),
        "bridge_error": nav_delta-pnl_delta-cash_delta+cost_delta,
        **({"cash_interest_delta": cash_delta} if "cash_interest" in x else {}),
    }


def _digest(obj: dict) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_execution_study(directory: Path) -> dict:
    """Run the frozen 3 x 2 x 3 matrix, aggregate-only, no registered artifacts."""
    base = ExecutionPolicy(initial_cash=INITIAL_CASH, turnover_limit=1.0, missing_mark="raise")
    runs = []
    comparisons = []
    for panel_id in sorted(PANEL_SHA256):
        returns, ppy = load_pinned_panel(directory, panel_id)
        results = {}
        for strategy in POLICIES:
            targets, adv, sigma, eligible = build_inputs(returns, strategy)
            for limit in PARTICIPATION_LIMITS:
                policy = replace(base, participation_limit=limit)
                result = simulate_execution(targets, returns, adv, sigma, eligible, policy)
                results[strategy, limit] = result
                summary = aggregate_execution(result, adv, policy)
                if not summary["reconciliation"]["passes"]:
                    raise ValueError("execution ledger did not reconcile")
                runs.append({
                    "panel": panel_id, "panel_sha256": PANEL_SHA256[panel_id], "strategy": strategy,
                    "participation_limit": limit, "periods_per_year": ppy,
                    "summary": summary,
                })
        for limit in PARTICIPATION_LIMITS:
            comparisons.append({
                "panel": panel_id, "participation_limit": limit,
                "contrast": "inverse_volatility_minus_equal_weight",
                **aligned_attribution(results["inverse_volatility", limit], results["equal_weight", limit]),
            })
        for strategy in POLICIES:
            for limit in PARTICIPATION_LIMITS[1:]:
                comparisons.append({
                    "panel": panel_id, "participation_limit": limit,
                    "contrast": f"{strategy}_minus_2pct_participation",
                    **aligned_attribution(results[strategy, limit], results[strategy, PARTICIPATION_LIMITS[0]]),
                })
    receipt = {
        "schema": "exploratory_execution_study_v1",
        "evidence": "synthetic_returns_hypothetical_liquidity_not_market_evidence",
        "assumptions": {
            "hypothetical_adv_dollars_per_asset_per_bar": HYPOTHETICAL_ADV,
            "initial_cash_dollars": INITIAL_CASH, "lookback_bars": LOOKBACK,
            "rebalance_bars": REBALANCE, "volatility_floor": VOL_FLOOR,
            "policies": list(POLICIES), "participation_limits": list(PARTICIPATION_LIMITS),
            "turnover_limit": base.turnover_limit, "fee_bps": base.fee_bps,
            "half_spread_bps": base.half_spread_bps, "impact_kappa": base.impact_kappa,
            "missing_mark": base.missing_mark,
            "order_expiry": "one_bar", "lag_bars": 1,
        },
        "runs": runs, "comparisons": comparisons,
    }
    return {**receipt, "receipt_sha256": _digest(receipt)}


def verify_study_receipt(receipt: dict) -> bool:
    """Verify aggregate receipt contents against its embedded hash."""
    try:
        return receipt.get("receipt_sha256") == _digest({k:v for k,v in receipt.items() if k != "receipt_sha256"})
    except (ValueError, TypeError):
        return False
