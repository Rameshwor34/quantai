"""Stipulated credit and dual-curve swap economics, not market calibration."""

from __future__ import annotations

import math

from quantai.multicurrency.model import symbol
from quantai.research.derivative_economics import day, fields, number, sequence
from quantai.research.fixed_income import FixedCouponBond, bootstrap_par_curve


def parse_curve(value):
    fields(value, {"as_of", "currency", "frequency", "par_grid"}, "modeled par curve")
    return bootstrap_par_curve(**value)


def actual_fraction(start, end, convention):
    """Explicit periods using ACT/360, ACT/365F or Eurobond 30E/360."""
    a, b = day(start), day(end)
    if a >= b:
        raise ValueError("positive accrual period required")
    if convention == "ACT/360":
        return (b - a).days / 360
    if convention == "ACT/365F":
        return (b - a).days / 365
    if convention == "30E/360":
        numerator = 360 * (b.year - a.year) + 30 * (b.month - a.month) + min(b.day, 30) - min(a.day, 30)
        if numerator <= 0:
            raise ValueError("nonpositive 30E/360 accrual period")
        return numerator / 360
    raise ValueError("unsupported explicit day count; no guessed convention")


def credit_report(value):
    """Reduced-form flat-hazard expected cashflow with recovery of face.

    A default anywhere in a coupon interval pays a stipulated fraction of
    face at its end, no accrued coupon. Hazard is a scenario, not inferred
    from spread. No stochastic rates, restructuring, calibration or recovery
    timing beyond model coupon points.
    """
    fields(
        value,
        {"risk_free_curve", "bond", "annual_flat_hazard_bp", "recovery_fraction", "scenarios"},
        "credit scenario",
    )
    curve = parse_curve(value["risk_free_curve"])
    bond = FixedCouponBond.parse(value["bond"])
    if bond.currency != curve.currency or bond.boundaries[0] != curve.as_of:
        raise ValueError("same currency and bond opening-date/curve-date required")
    h = number(value["annual_flat_hazard_bp"], "flat continuous hazard bp", 0, 100000) / 10000
    rec = number(value["recovery_fraction"], "recovery of face fraction", 0, 1)

    def calc(hazard, recovery):
        prev_surv = 1.0
        rows = []
        for d, c, p in bond.flows():
            t = (d - curve.as_of).days / 365
            surv = math.exp(-hazard * t)
            default_mass = prev_surv - surv
            recovery_cash = default_mass * recovery * bond.face
            expected_scheduled = surv * (c + p)
            df = curve.discount(t)
            rows.append(
                {
                    "date": d.isoformat(),
                    "survival_probability": surv,
                    "interval_default_probability": default_mass,
                    "expected_survival_cashflow": expected_scheduled,
                    "expected_recovery_cashflow": recovery_cash,
                    "discount_factor": df,
                    "expected_model_pv": (expected_scheduled + recovery_cash) * df,
                }
            )
            prev_surv = surv
        pv = math.fsum(r["expected_model_pv"] for r in rows)
        probability_residual = prev_surv + math.fsum(r["interval_default_probability"] for r in rows) - 1
        if abs(probability_residual) > 1e-12:
            raise ArithmeticError("credit default/survival probability mass does not reconcile")
        return {
            "hazard_bp": hazard * 10000,
            "recovery_fraction": recovery,
            "expected_credit_price": pv,
            "cumulative_default_probability": 1 - prev_surv,
            "probability_mass_residual": probability_residual,
            "cashflows": rows,
        }

    default_free = calc(0, 0)["expected_credit_price"]
    current = calc(h, rec)
    scenarios = []
    names = set()
    for row in sequence(value["scenarios"], "credit scenarios", 1, 20):
        fields(row, {"label", "annual_flat_hazard_bp", "recovery_fraction"}, "credit shock")
        name = symbol(row["label"])
        if name in names:
            raise ValueError("duplicate credit scenario")
        names.add(name)
        p = calc(
            number(row["annual_flat_hazard_bp"], "hazard bp", 0, 100000) / 10000,
            number(row["recovery_fraction"], "recovery", 0, 1),
        )
        scenarios.append(
            {
                "label": name,
                **p,
                "price_change_from_base": p["expected_credit_price"] - current["expected_credit_price"],
            }
        )
    return {
        "scope": "stipulated constant hazard and recovery at coupon boundary, not market spread or actual defaults",
        "currency": curve.currency,
        "default_free_model_price": default_free,
        "base": current,
        "default_free_minus_credit_model_price": default_free - current["expected_credit_price"],
        "scenarios": scenarios,
    }


def swap_report(value):
    """Forward-starting vanilla fixed/floating modeled PV.

    Fixed leg and projected floating leg share dates, but not necessarily
    accrual conventions. The floating rate for each period is the simple
    forward rate implied by a *separate* stipulated projection curve.
    Payment at period end; no overnight compounding, reset lag, collateral
    transfers, basis swaps, fixings or actual execution.
    """
    fields(
        value,
        {
            "discount_curve",
            "projection_curve",
            "payment_boundaries",
            "fixed_day_count",
            "floating_day_count",
            "notional",
            "fixed_rate_bp",
            "direction",
            "scenarios",
        },
        "swap",
    )
    dc, pc = parse_curve(value["discount_curve"]), parse_curve(value["projection_curve"])
    if dc.as_of != pc.as_of or dc.currency != pc.currency:
        raise ValueError("same swap currency and valuation date required")
    dates = sequence(value["payment_boundaries"], "swap payment boundaries", 2, 121)
    parsed = [day(d) for d in dates]
    if parsed[0] < dc.as_of or any(a >= b for a, b in zip(parsed[:-1], parsed[1:], strict=True)):
        raise ValueError("strictly ordered future/current swap accrual boundaries required")
    n = number(value["notional"], "stipulated notional", 0.01, 10**12)
    fixed_bp = number(value["fixed_rate_bp"], "fixed leg annual rate bp", -5000, 10000)
    if value["direction"] not in ("pay_fixed", "receive_fixed"):
        raise ValueError("explicit swap direction required")
    d = 1 if value["direction"] == "receive_fixed" else -1
    periods = [
        (
            (a - dc.as_of).days / 365,
            (b - dc.as_of).days / 365,
            actual_fraction(s, e, value["fixed_day_count"]),
            actual_fraction(s, e, value["floating_day_count"]),
            s,
            e,
        )
        for a, b, s, e in zip(parsed[:-1], parsed[1:], dates[:-1], dates[1:], strict=True)
    ]

    def calc(discount_shock, projection_shock):
        rows = []
        for t0, t1, af_fixed, af_float, start, end in periods:
            df = dc.discount(t1, parallel_bp=discount_shock)
            projection_start = pc.discount(t0, parallel_bp=projection_shock)
            projection_end = pc.discount(t1, parallel_bp=projection_shock)
            flt = (projection_start / projection_end - 1) / af_float
            fixed_cash = n * fixed_bp / 10000 * af_fixed
            float_cash = n * flt * af_float
            rows.append(
                {
                    "accrual_start": start,
                    "payment": end,
                    "fixed_year_fraction": af_fixed,
                    "floating_year_fraction": af_float,
                    "discount_factor": df,
                    "projection_df_start": projection_start,
                    "projection_df_end": projection_end,
                    "projected_simple_forward_rate_bp": flt * 10000,
                    "fixed_cashflow": fixed_cash,
                    "projected_floating_cashflow": float_cash,
                    "fixed_pv": fixed_cash * df,
                    "projected_floating_pv": float_cash * df,
                }
            )
        fixed_pv = math.fsum(r["fixed_pv"] for r in rows)
        float_pv = math.fsum(r["projected_floating_pv"] for r in rows)
        annuity = n * math.fsum(r["fixed_year_fraction"] * r["discount_factor"] for r in rows)
        if annuity <= 0:
            raise ArithmeticError("positive swap fixed annuity required")
        return {
            "discount_continuous_zero_shock_bp": discount_shock,
            "projection_continuous_zero_shock_bp": projection_shock,
            "fixed_leg_pv": fixed_pv,
            "projected_floating_leg_pv": float_pv,
            "signed_swap_pv": d * (fixed_pv - float_pv),
            "model_par_fixed_rate_bp": 10000 * float_pv / annuity,
            "cashflows": rows,
        }

    base = calc(0.0, 0.0)
    scenarios = []
    names = set()
    for s in sequence(value["scenarios"], "swap scenario grid", 1, 20):
        fields(s, {"label", "discount_curve_shock_bp", "projection_curve_shock_bp"}, "swap curve shock")
        name = symbol(s["label"])
        if name in names:
            raise ValueError("duplicate swap scenario")
        names.add(name)
        changed = calc(
            number(s["discount_curve_shock_bp"], "discount shock", -1000, 1000),
            number(s["projection_curve_shock_bp"], "projection shock", -1000, 1000),
        )
        scenarios.append(
            {"label": name, **changed, "signed_pv_change": changed["signed_swap_pv"] - base["signed_swap_pv"]}
        )
    return {
        "scope": "stipulated independent par-derived projection/discount curves; no observed curve, fixing, collateral or realized cashflow",
        "currency": dc.currency,
        "direction": value["direction"],
        "fixed_rate_bp": fixed_bp,
        "fixed_day_count": value["fixed_day_count"],
        "floating_day_count": value["floating_day_count"],
        "base": base,
        "scenarios": scenarios,
    }
