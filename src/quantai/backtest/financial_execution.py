"""Cash-funded offline execution economics using the existing dollar ledger.

One held-return horizon per bar; no real depth, orders, partial settlement,
borrowing or broker connectivity. "Dollars" in the upstream engine denote
notional in the caller-declared common currency.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import _financial_reference_support, _validate_frame
from quantai.backtest.execution import ExecutionPolicy, simulate_execution
from quantai.backtest.execution_study import aggregate_execution, aligned_attribution
from quantai.backtest.metrics import reconciled_summary
from quantai.multicurrency.model import code


def cash_accrual_returns(annual_bps: pd.Series, initial_valuation_time: pd.Timestamp, *,
                         day_count: str, currency: str) -> pd.Series:
    """Convert stipulated simple annual bp to explicit whole-day interval returns.

    ACT/360 and ACT/365F only: require a constant time-of-day in UTC (or
    consistent naive dates in synthetic fixtures). No assumed quotation,
    forward fill, yield-to-total-return conversion, floating index or 30/360.
    """
    code(currency)
    if day_count not in {"ACT/360", "ACT/365F"}:
        raise ValueError("supported declared day counts are ACT/360 and ACT/365F")
    idx = annual_bps.index
    if not isinstance(idx, pd.DatetimeIndex) or not len(idx) or not idx.is_unique or idx.hasnans:
        raise ValueError("cash accrual needs a dated unique calendar")
    initial = pd.Timestamp(initial_valuation_time)
    if pd.isna(initial) or (initial.tzinfo is None) != (idx.tz is None):
        raise ValueError("initial accrual clock must use the same timezone convention")
    elapsed = (idx - pd.DatetimeIndex([initial, *idx[:-1]])) / pd.Timedelta(days=1)
    days = np.asarray(elapsed, dtype=float)
    quotes = annual_bps.to_numpy(dtype=float)
    if not np.isfinite(days).all() or (days <= 0).any() or (days != np.floor(days)).any():
        raise ValueError("cash accrual requires positive whole-day intervals")
    if not np.isfinite(quotes).all():
        raise ValueError("explicit finite annual cash quote is required for every period")
    divisor = 360 if day_count == "ACT/360" else 365
    result = quotes * days / (10000 * divisor)
    if not np.isfinite(result).all() or (result <= -1).any():
        raise ValueError("stipulated cash period return is invalid")
    return pd.Series(result, index=idx)


def run_cash_funded_financial_audit(
    weights: pd.DataFrame, returns: pd.DataFrame, *, benchmark_returns: pd.Series,
    benchmark_coverage: pd.Series, risk_free_returns: pd.Series, returns_basis: str,
    benchmark_basis: str, benchmark_source: str, benchmark_currency: str, risk_free_source: str,
    risk_free_currency: str, currency: str, sampling: str, periods_per_year: float,
    initial_valuation_time: pd.Timestamp, cost_model: CostModel,
    sigma: pd.DataFrame, adv: pd.DataFrame, eligible: pd.DataFrame,
    participation_limit: float, turnover_limit: float,
    tail_alpha: float = .95, downside_target_return: float = 0., regular_periods: bool = False,
    hac_lag: int | None = None,
    free_cash_returns: pd.Series | None = None,
) -> dict:
    """Replay the same target/cap policy with and without modeled friction.

    The upstream ledger sizes target notionals from actual opening NAV every
    bar, scales buys to available cash, and records separate fee/spread/impact
    currency amounts. No static AUM coefficient or assumed zero missing cost.
    The zero-friction counterfactual recomputes holdings under identical caps;
    terminal wealth difference includes path/exposure effects, not pure costs.
    """
    _validate_frame(weights, "weights")
    idx = weights.index
    if not isinstance(idx, pd.DatetimeIndex):
        raise ValueError("cash-funded financial audit requires dated returns")
    bench_support, coverage = _financial_reference_support(
        idx, benchmark_returns=benchmark_returns, benchmark_coverage=benchmark_coverage,
        risk_free_returns=risk_free_returns, returns_basis=returns_basis, benchmark_basis=benchmark_basis,
        benchmark_source=benchmark_source, benchmark_currency=benchmark_currency,
        risk_free_currency=risk_free_currency, currency=currency,
    )
    for label, frame in (("returns", returns), ("sigma", sigma), ("adv", adv), ("eligible", eligible)):
        if not isinstance(frame, pd.DataFrame) or not frame.index.equals(idx) or not frame.columns.equals(weights.columns):
            raise ValueError(f"{label} must match the declared execution calendar and assets exactly")
    if not all(pd.api.types.is_bool_dtype(dtype) for dtype in eligible.dtypes) or eligible.isna().any().any():
        raise ValueError("eligibility must contain explicit booleans without missing values")
    # Prior decision inputs are observed by the DECISION row, not execution
    # row. Ineligible orders remain explicitly restricted rather than inferred
    # eligible/zero-cost from a missing ADV or sigma. Terminal decision has no
    # next bar in this replay and is excluded from this input gate.
    active = weights.notna().any(axis=1).to_numpy().copy()
    active[-1] = False
    required = active[:, None] & eligible.to_numpy(dtype=bool)
    a, s = adv.to_numpy(dtype=float), sigma.to_numpy(dtype=float)
    if (required & (~np.isfinite(a) | (a <= 0) | ~np.isfinite(s) | (s < 0))).any():
        raise ValueError("eligible decision requires causal positive ADV and finite nonnegative volatility")
    policy = ExecutionPolicy(initial_cash=cost_model.capital, participation_limit=participation_limit,
                             turnover_limit=turnover_limit, fee_bps=cost_model.fee_bps,
                             half_spread_bps=cost_model.half_spread_bps, impact_kappa=cost_model.impact_kappa,
                             missing_mark="raise")
    zero = replace(policy, fee_bps=0., half_spread_bps=0., impact_kappa=0.)
    funded = simulate_execution(weights, returns, adv, sigma, eligible, policy, free_cash_returns=free_cash_returns)
    frictionless = simulate_execution(weights, returns, adv, sigma, eligible, zero, free_cash_returns=free_cash_returns)
    # Do not hide unpriced microscopic residual holdings in a financial audit.
    for result in (funded, frictionless):
        if (returns.isna() & result.ending_positions.gt(0)).to_numpy().any():
            raise ValueError("missing return for positive residual held position")
    actual, counter = aggregate_execution(funded, adv, policy), aggregate_execution(frictionless, adv, zero)
    bridge = aligned_attribution(funded, frictionless)
    if not (actual["reconciliation"]["passes"] and counter["reconciliation"]["passes"] and abs(bridge["bridge_error"]) <= 1e-6
            and abs(actual["net_pnl_identity_error"]) <= 1e-6 and abs(counter["net_pnl_identity_error"]) <= 1e-6):
        raise ArithmeticError("modeled cash-funded ledger or paired attribution failed reconciliation")
    refs = dict(expected_dates=idx, risk_free_returns=risk_free_returns, currency=currency,
                sampling=sampling, risk_free_source=risk_free_source, risk_free_currency=risk_free_currency,
                periods_per_year=periods_per_year, initial_valuation_time=initial_valuation_time,
                tail_alpha=tail_alpha, downside_target_return=downside_target_return,
                regular_periods=regular_periods, hac_lag=hac_lag)
    return {"profile": "financial-audit-cash-funded-v1", "scope": "hypothetical long-only cash-funded execution; no actual fills, financing or market capacity claim",
            "currency": currency, "unit": "common-currency notional; ADV is a caller-supplied proxy",
            "initial_cash": policy.initial_cash, "participation_limit": policy.participation_limit,
            "turnover_limit": policy.turnover_limit, "fee_bps": policy.fee_bps, "half_spread_bps": policy.half_spread_bps,
            "impact_kappa": policy.impact_kappa, "missing_held_returns": "reject", "cash_interest_included": free_cash_returns is not None,
            "benchmark_source": benchmark_source, "benchmark_currency": benchmark_currency,
            "benchmark_support": bench_support, "benchmark_min_eligible_weight_coverage": float(coverage.min()),
            "net": reconciled_summary(funded.ledger.net_return, **refs),
            "zero_friction_net": reconciled_summary(frictionless.ledger.net_return, **refs),
            "benchmark": reconciled_summary(benchmark_returns, **refs),
            "funded_ledger": actual, "zero_friction_ledger": counter, "funded_minus_zero_friction": bridge,
            "bridge_definition": ("terminal NAV difference equals market P&L difference plus cash interest difference minus modeled cost difference; endogenous exposure differences are not uniquely attributed"
                                  if free_cash_returns is not None else "terminal NAV difference equals market P&L difference minus modeled cost difference; endogenous exposure differences are not uniquely attributed"),
            "gross_traded_notional_definition": "sum absolute currency fills; turnover is gross traded notional over opening NAV, not half-L1 target turnover"}
