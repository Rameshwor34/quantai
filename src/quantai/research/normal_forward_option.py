"""Signed-forward European normal model, never a market or clearing calibration.

Normal volatility is an absolute annualized quote-unit standard deviation,
not Black/Black-Scholes fractional volatility. Discount factor stipulated.
"""
from __future__ import annotations

import math
from datetime import date

from quantai.research.derivative_economics import cdf, number, pdf

NORMAL_VOL_UNIT = "USD_per_barrel_per_sqrt_year"


def normal_forward_option(*, kind: str, forward: float, strike: float, years: float,
                          discount: float, normal_vol: float, normal_vol_unit: str) -> dict:
    """European option premium and forward Greeks under a normal terminal forward."""
    if kind not in ("call", "put") or normal_vol_unit != NORMAL_VOL_UNIT:
        raise ValueError("explicit call/put and absolute normal volatility unit required")
    f = number(forward, "stipulated signed forward USD/barrel", -10**6, 10**6)
    k = number(strike, "stipulated signed strike USD/barrel", -10**6, 10**6)
    t = number(years, "stipulated horizon years", 1e-8, 10)
    disc = number(discount, "stipulated discount factor", 0.001, 1000)
    vol = number(normal_vol, "absolute annual normal vol", 0, 100000)
    if 0 < vol < 1e-8:
        raise ValueError("positive normal vol below supported numerical range")
    root = math.sqrt(t)
    diff = f - k
    sign = 1 if kind == "call" else -1
    lower = disc * max(sign * diff, 0.0)
    if vol == 0.0:
        return {"premium_per_barrel": lower, "intrinsic_lower_bound": lower,
                "forward_delta": None, "forward_gamma": None, "vega_per_absolute_vol_unit": None,
                "normal_vol_unit": NORMAL_VOL_UNIT, "lognormal_volatility": None,
                "upper_bound_from_positive_underlying_not_applicable": True,
                "actual_option_quote": None, "scope": "stipulated European normal model"}
    scale = vol * root
    d = diff / scale
    tail = abs(d)
    # Common nonnegative extrinsic value, avoids subtracting two large
    # in-the-money price components and preserves call-put parity.
    time_value = scale * (pdf(tail) - tail * cdf(-tail))
    if time_value < -1e-13 * max(scale, 1.0):
        raise ArithmeticError("normal extrinsic value materially below zero")
    price = lower + disc * max(0.0, time_value)
    delta = disc * cdf(d) if kind == "call" else -disc * cdf(-d)
    gamma = disc * pdf(d) / scale
    vega = disc * root * pdf(d)
    if not all(map(math.isfinite, (price, delta, gamma, vega))):
        raise ArithmeticError("nonfinite normal model result")
    return {"premium_per_barrel": price, "intrinsic_lower_bound": lower,
            "forward_delta": delta, "forward_gamma": gamma, "vega_per_absolute_vol_unit": vega,
            "normal_vol_unit": NORMAL_VOL_UNIT, "lognormal_volatility": None,
            "upper_bound_from_positive_underlying_not_applicable": True,
            "actual_option_quote": None, "scope": "stipulated European normal model"}


def implied_normal_vol(*, kind: str, forward: float, strike: float, years: float,
                       discount: float, target_premium: float, max_normal_vol: float,
                       normal_vol_unit: str) -> dict:
    """Invert within explicit absolute-vol bracket, fail closed at thin boundaries."""
    target = number(target_premium, "stipulated premium USD/barrel", 0, 10**9)
    cap = number(max_normal_vol, "explicit absolute volatility search ceiling", 1e-8, 100000)
    args = dict(kind=kind, forward=forward, strike=strike, years=years,
                discount=discount, normal_vol_unit=normal_vol_unit)
    lower = normal_forward_option(**args, normal_vol=0)["premium_per_barrel"]
    upper = normal_forward_option(**args, normal_vol=cap)["premium_per_barrel"]
    base = {"implied_normal_vol": None, "normal_vol_unit": NORMAL_VOL_UNIT,
            "implied_lognormal_vol": None, "actual_market_calibration": False}
    tol = 1e-12 * max(1.0, lower, target)
    if target < lower - tol:
        return base | {"status": "withheld_below_intrinsic", "repricing_residual": None}
    if target <= lower + tol:
        return base | {"status": "withheld_intrinsic_boundary_not_identified", "repricing_residual": None}
    if target >= upper - tol:
        return base | {"status": "withheld_outside_open_volatility_bracket", "repricing_residual": None}
    low, high = 0.0, cap
    for _ in range(96):
        mid = (low + high) / 2
        price = normal_forward_option(**args, normal_vol=mid)["premium_per_barrel"] if mid >= 1e-8 else lower
        if price < target:
            low = mid
        else:
            high = mid
    vol = (low + high) / 2
    if vol < 1e-8:
        return base | {"status": "withheld_numerical_resolution", "repricing_residual": None}
    trial = normal_forward_option(**args, normal_vol=vol)
    residual = trial["premium_per_barrel"] - target
    if abs(residual) > max(tol, 1e-10) or trial["vega_per_absolute_vol_unit"] <= 1e-10:
        return base | {"status": "withheld_unstable_inversion", "repricing_residual": None}
    return base | {"status": "stipulated_bounded_inversion", "implied_normal_vol": vol,
                   "repricing_residual": residual}


def documented_cme_lc_regime(trade_date: date, *, clearing_code: str, phase: str) -> dict:
    """Retrospective limited 2020 LC/LO notice labels; not historical receipt."""
    if type(trade_date) is not date or phase not in ("pre_end_cycle", "end_cycle", "unknown"):
        raise ValueError("explicit trade date and phase required")
    # Only two individually checked option product identities. CL is the
    # referenced futures contract, not an option-pricing style.
    if clearing_code not in ("LC", "LO"):
        regime = "unreviewed_product"
    elif trade_date < date(2020, 4, 22):
        regime = "prior_model_not_resolved_by_this_notice"
    elif trade_date == date(2020, 4, 22) and phase != "end_cycle":
        regime = ("before_stated_switch_margin_cycle" if phase == "pre_end_cycle"
                  else "activation_day_phase_unresolved")
    elif trade_date < date(2020, 8, 31):
        regime = "documented_bachelier_margin_valuation_regime"
    elif trade_date == date(2020, 8, 31):
        regime = "documented_trade_date_reversion_prior_model_identity_unresolved"
    else:
        regime = "after_bounded_documentary_review"
    return {"trade_date": trade_date.isoformat(), "clearing_code": clearing_code, "phase": phase,
            "retrospective_documentary_regime": regime, "historical_publication_utc": None,
            "historical_receipt_utc": None, "actual_clearing_model_inputs": None,
            "actual_contract_pricing": None, "historical_as_known_regime_verified": False}


def signed_call_slice_report(payload: dict) -> dict:
    """Stipulated signed-strike European call bid/ask grid, one expiry only.

    No forward-relative normalization, zero-strike unit anchor, or upper
    bound derived from a positive underlying. No calendar or smooth surface.
    """
    import numpy as np
    from scipy.optimize import linprog

    from quantai.multicurrency.model import clock, symbol
    from quantai.research.derivative_economics import fields, integer, sequence

    fields(payload, {"schema", "data_scope", "reference_id", "evaluation_at", "max_age_seconds",
                     "forward", "years", "discount", "normal_vol_unit", "max_normal_vol", "quotes"},
           "signed single-expiry chain")
    if (payload["schema"] != "quantai-signed-normal-call-slice-v1"
            or payload["data_scope"] != "stipulated_signed_european_calls"
            or payload["normal_vol_unit"] != NORMAL_VOL_UNIT):
        raise ValueError("explicit signed European call scenario and absolute normal units required")
    ref = symbol(payload["reference_id"])
    evaluation = clock(payload["evaluation_at"])
    max_age = integer(payload["max_age_seconds"], "maximum quote age", 1, 86400)
    f = number(payload["forward"], "signed forward", -10**6, 10**6)
    t = number(payload["years"], "explicit years", 1e-8, 10)
    df = number(payload["discount"], "discount factor", 0.001, 1000)
    cap = number(payload["max_normal_vol"], "absolute normal volatility ceiling", 1e-8, 100000)
    quotes = sequence(payload["quotes"], "bounded signed call grid", 3, 24)
    strikes, bids, asks, lows, highs, stale = [], [], [], [], [], []
    for i, quote in enumerate(quotes):
        fields(quote, {"strike", "bid", "ask", "source_at", "observed_at"}, "signed call quote")
        k = number(quote["strike"], "signed strike", -10**6, 10**6)
        if strikes and k - strikes[-1] < 0.001:
            raise ValueError("strict increasing sufficiently separated signed strikes required")
        bid = number(quote["bid"], "nonnegative premium bid", 0, 10**9)
        ask = number(quote["ask"], "nonnegative premium ask", 0, 10**9)
        source, observed = clock(quote["source_at"]), clock(quote["observed_at"])
        if bid > ask or not source <= observed <= evaluation:
            raise ValueError("crossed quotes or invalid chronology")
        strikes.append(k)
        bids.append(bid)
        asks.append(ask)
        lower = max(bid, df * max(f-k, 0))
        lows.append(lower)
        highs.append(ask)
        if (evaluation - source).total_seconds() > max_age:
            stale.append({"index": i, "reason": "stale_quote"})
        if lower > ask:
            stale.append({"index": i, "reason": "bid_ask_disjoint_from_intrinsic"})
    base = {"schema": "quantai-signed-normal-call-slice-report-v1", "reference_id": ref,
            "scope": "stipulated one-expiry signed strike call grid only; no calendar surface",
            "actual_market_surface": None, "actual_market_calibration": False}
    if stale:
        return base | {"status": "withheld_stale_or_intrinsic", "withheld": stale, "points": None}
    n = len(strikes)
    rows, rhs = [], []

    def constraint(coefficients, bound):
        row = np.zeros(2*n)
        for i, w in coefficients.items():
            row[i] = w
        rows.append(row)
        rhs.append(bound)

    for i in range(n):
        midpoint = (bids[i]+asks[i])/2
        constraint({i: 1, n+i: -1}, midpoint)
        constraint({i: -1, n+i: -1}, -midpoint)
        if i:
            width = strikes[i]-strikes[i-1]
            constraint({i: 1, i-1: -1}, 0)
            constraint({i: -1, i-1: 1}, df*width)
        if i >= 2:
            left, right = strikes[i-1]-strikes[i-2], strikes[i]-strikes[i-1]
            constraint({i-2: -1/left, i-1: 1/left+1/right, i: -1/right}, 0)
    res = linprog(np.r_[np.zeros(n), np.ones(n)], A_ub=np.asarray(rows), b_ub=np.asarray(rhs),
                  bounds=[*zip(lows, highs, strict=True), *[(0, None) for _ in strikes]], method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        status = "withheld_infeasible_signed_grid" if res.status == 2 else "withheld_solver_unverified"
        return base | {"status": status, "points": None}
    fitted = res.x[:n]
    slopes = np.diff(fitted)/np.diff(strikes)
    residual = max(0.0, max(lo-v for lo, v in zip(lows, fitted, strict=True)),
                   max(v-hi for v, hi in zip(fitted, highs, strict=True)), float(max(slopes)),
                   float(max(-df-slopes)), float(max(-np.diff(slopes))))
    if residual > 1e-7:
        return base | {"status": "withheld_unverified_constraint_residual", "points": None}
    points = []
    for i, (strike, value) in enumerate(zip(strikes, fitted, strict=True)):
        premium = float(value)
        if premium < 0:
            return base | {"status": "withheld_negative_solver_premium", "points": None}
        iv = implied_normal_vol(kind="call", forward=f, strike=strike, years=t, discount=df,
                                target_premium=premium, max_normal_vol=cap, normal_vol_unit=NORMAL_VOL_UNIT)
        points.append({"strike": strike, "native_bid": bids[i], "native_ask": asks[i],
                       "stipulated_grid_premium": premium, "normal_volatility": iv})
    return base | {"status": "stipulated_finite_signed_grid_feasible",
                   "constraint_residual": float(residual), "points": points}
