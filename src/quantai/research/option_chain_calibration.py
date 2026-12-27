"""Finite-grid no-arbitrage feasibility for stipulated option-chain scenarios.

Uses normalized European calls at common forward moneyness with deterministic
carry. Not a calibrated actual-market surface or continuous interpolation.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import linprog

from quantai.multicurrency.model import clock, code, symbol
from quantai.research.derivative_economics import cdf, fields, integer, maturity_days, number, sequence


def normalized_call(k: float, sigma: float, years: float) -> float:
    width = sigma * math.sqrt(years)
    d1 = -math.log(k) / width + width / 2
    return cdf(d1) - k * cdf(d1 - width)


def normalized_implied_vol(k, price, years):
    low, high = 0.0001, 3.0
    if not normalized_call(k, low, years) + 1e-12 < price < normalized_call(k, high, years) - 1e-12:
        return None
    for _ in range(80):
        mid = (low + high) / 2
        if normalized_call(k, mid, years) < price:
            low = mid
        else:
            high = mid
    sigma = (low + high) / 2
    if abs(normalized_call(k, sigma, years) - price) > 1e-10:
        return None
    return sigma


def chain_report(payload):
    required = {
        "schema",
        "data_scope",
        "underlying",
        "currency",
        "as_of",
        "evaluation_at",
        "max_age_seconds",
        "forward_moneyness",
        "maturities",
    }
    fields(payload, required, "finite option chain")
    if (
        payload["schema"] != "quantai-option-chain-scenario-v1"
        or payload["data_scope"] != "stipulated_deterministic_carry_scenario"
    ):
        raise ValueError("stipulated deterministic-carry chain v1 required")
    underlying, currency = symbol(payload["underlying"]), code(payload["currency"])
    valuation = clock(payload["evaluation_at"])
    if valuation.date().isoformat() != payload["as_of"]:
        raise ValueError("valuation date/cutoff mismatch")
    max_age = integer(payload["max_age_seconds"], "quote age cutoff", 1, 86400)
    moneyness = [
        number(k, "forward moneyness", 0.05, 10)
        for k in sequence(payload["forward_moneyness"], "grid", 3, 24)
    ]
    if any(b - a < 0.0001 for a, b in zip(moneyness[:-1], moneyness[1:], strict=True)):
        raise ValueError("strictly increasing well-separated common moneyness grid required")
    slices = sequence(payload["maturities"], "chain maturities", 2, 12)
    years = []
    normalized = []
    original = []
    bounds = []
    midpoints = []
    withheld = []
    grid_n = len(moneyness)
    n = len(slices) * grid_n
    for j, s in enumerate(slices):
        fields(
            s, {"expiry", "stipulated_forward", "stipulated_discount_factor", "call_quotes"}, "chain maturity"
        )
        t = maturity_days(payload["as_of"], s["expiry"]) / 365
        if years and t <= years[-1]:
            raise ValueError("maturities strictly increasing and unique")
        years.append(t)
        forward = number(s["stipulated_forward"], "modeled forward", 0.000001, 10**9)
        df = number(s["stipulated_discount_factor"], "modeled discount factor", 0.001, 1000)
        unit = forward * df
        quotes = sequence(s["call_quotes"], "native call quotes on complete grid", grid_n, grid_n)
        for i, q in enumerate(quotes):
            fields(q, {"bid", "ask", "source_at", "observed_at"}, "stipulated call quote")
            bid = number(q["bid"], "quote bid", 0, 10**12)
            ask = number(q["ask"], "quote ask", 0, 10**12)
            source, observed = clock(q["source_at"]), clock(q["observed_at"])
            if bid > ask or not source <= observed <= valuation:
                raise ValueError("crossed bid/ask or invalid evidence chronology")
            age = (valuation - source).total_seconds()
            low, high = bid / unit, ask / unit
            k = moneyness[i]
            lower, upper = max(low, 1 - k, 0), min(high, 1)
            index = j * grid_n + i
            if age > max_age:
                withheld.append({"index": index, "reason": "stale_quote"})
            if lower > upper:
                withheld.append({"index": index, "reason": "bid_ask_disjoint_from_model_bounds"})
            bounds.append((lower, upper))
            midpoints.append((low + high) / 2)
            normalized.append((low, high))
            original.append(
                {
                    "expiry": s["expiry"],
                    "forward_moneyness": k,
                    "modeled_strike": forward * k,
                    "stipulated_discounted_forward": unit,
                    "native_bid": bid,
                    "native_ask": ask,
                    "quote_age_seconds": age,
                }
            )
    base = {
        "schema": "quantai-option-chain-report-v1",
        "underlying": underlying,
        "currency": currency,
        "valuation_at": payload["evaluation_at"],
        "grid_size": n,
        "scope": "stipulated finite-grid European call model; deterministic carry; no continuous fitted or executable surface",
    }
    if withheld:
        return {
            **base,
            "status": "withheld_stale_or_outside_model_bounds",
            "withheld_quotes": withheld,
            "fitted_points": None,
            "constraint_residual": None,
        }
    # c is native call / (D*F). z is absolute midpoint deviation.
    # All inequalities are explicitly constructed and independently
    # checked after solve. Deterministic proportional carry implies the
    # normalized underlying martingale, hence calls at fixed K/F cannot
    # decline with maturity under this model. No claim for arbitrary
    # stochastic rate/dividend markets or unmatched actual strikes.
    rows = []
    rhs = []
    names = []

    def constraint(weights, b, label):
        row = np.zeros(2 * n, dtype=float)
        for i, v in weights.items():
            row[i] = v
        rows.append(row)
        rhs.append(b)
        names.append(label)

    for j in range(len(slices)):
        ix = j * grid_n
        for i in range(grid_n):
            k = ix + i
            constraint({k: 1, n + k: -1}, midpoints[k], "absolute_midpoint_deviation")
            constraint({k: -1, n + k: -1}, -midpoints[k], "absolute_midpoint_deviation")
            if i > 0:
                dx = moneyness[i] - moneyness[i - 1]
                constraint({k: 1, k - 1: -1}, 0, "strike_monotonicity")
                constraint({k: -1, k - 1: 1}, dx, "strike_slope_lower_bound")
            if i == 1:
                # First convexity inequality uses anchored call at strike
                # zero, c(0)=1. Divide each price diff by corresponding
                # strike width, then require slopes nondecreasing.
                left = moneyness[0]
                right = moneyness[1] - moneyness[0]
                constraint({k - 1: 1 / left + 1 / right, k: -1 / right}, 1 / left, "strike_convexity")
            if i >= 2:
                left = moneyness[i - 1] - moneyness[i - 2]
                right = moneyness[i] - moneyness[i - 1]
                constraint(
                    {k - 2: -1 / left, k - 1: 1 / left + 1 / right, k: -1 / right}, 0, "strike_convexity"
                )
            if j > 0:
                constraint({k - grid_n: 1, k: -1}, 0, "same_moneyness_calendar")
    A = np.array(rows)
    b = np.array(rhs)
    result = linprog(
        np.r_[np.zeros(n), np.ones(n)],
        A_ub=A,
        b_ub=b,
        bounds=[*bounds, *[(0, None) for _ in range(n)]],
        method="highs",
    )
    if result.status == 2:
        return {
            **base,
            "status": "withheld_infeasible_bid_ask_grid",
            "withheld_quotes": [],
            "fitted_points": None,
            "constraint_residual": None,
        }
    if not result.success or result.x is None or not np.isfinite(result.x).all():
        return {
            **base,
            "status": "withheld_solver_not_verified",
            "withheld_quotes": [],
            "fitted_points": None,
            "constraint_residual": None,
        }
    fitted = result.x[:n]
    # Independent economic residual computed from prices directly (not
    # objective or solver-reported slack).
    residuals = {
        "bid_ask_and_bounds": 0.0,
        "strike_slope": 0.0,
        "strike_convexity": 0.0,
        "same_moneyness_calendar": 0.0,
    }
    for i, c in enumerate(fitted):
        lower, upper = bounds[i]
        residuals["bid_ask_and_bounds"] = max(residuals["bid_ask_and_bounds"], lower - c, c - upper)
    for j in range(len(slices)):
        segment = np.r_[1.0, fitted[j * grid_n : (j + 1) * grid_n]]
        slopes = np.diff(segment) / np.diff(np.r_[0.0, moneyness])
        residuals["strike_slope"] = max(
            residuals["strike_slope"], float(np.max(slopes)), float(np.max(-1 - slopes))
        )
        residuals["strike_convexity"] = max(residuals["strike_convexity"], float(np.max(-np.diff(slopes))))
        if j > 0:
            residuals["same_moneyness_calendar"] = max(
                residuals["same_moneyness_calendar"],
                float(np.max(fitted[(j - 1) * grid_n : j * grid_n] - fitted[j * grid_n : (j + 1) * grid_n])),
            )
    matrix_residual = float(max(0.0, np.max(A @ result.x - b)))
    if max(*residuals.values(), matrix_residual) > 1e-8:
        return {
            **base,
            "status": "withheld_solver_residual_above_tolerance",
            "withheld_quotes": [],
            "fitted_points": None,
            "constraint_residual": {**residuals, "matrix": matrix_residual},
        }
    points = []
    for i, c in enumerate(fitted):
        j, k = divmod(i, grid_n)
        iv = normalized_implied_vol(moneyness[k], float(c), years[j])
        points.append(
            {
                **original[i],
                "normalized_bid": normalized[i][0],
                "normalized_ask": normalized[i][1],
                "normalized_midpoint": midpoints[i],
                "normalized_feasible_call": float(c),
                "model_call_native": float(c) * original[i]["stipulated_discounted_forward"],
                "normalized_midpoint_adjustment": float(c) - midpoints[i],
                "annual_implied_volatility": iv,
                "implied_total_variance": iv * iv * years[j] if iv is not None else None,
            }
        )
    return {
        **base,
        "status": "conditional_finite_grid_feasible",
        "withheld_quotes": [],
        "fitted_points": points,
        "constraint_residual": {**residuals, "matrix": matrix_residual},
        "sum_absolute_normalized_midpoint_adjustments": math.fsum(
            abs(float(c) - midpoints[i]) for i, c in enumerate(fitted)
        ),
        "constraints_count": len(names),
        "nonuniqueness_notice": "L1 midpoint distance can have multiple optima; no unique fit or extrapolation claimed",
    }
