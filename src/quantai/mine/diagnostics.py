"""Reproducible, non-operational MineAI sensitivity diagnostics."""

from __future__ import annotations

from numbers import Integral

import numpy as np

from quantai.mine.simulator import _value, miner_margin, simulate_miner


def operating_cost_scenario(price: float, difficulty: float, tariff: float, rig: str | dict = "s21_pro",
                            *, uptime: float = 1., auxiliary_power_fraction: float = 0.,
                            fixed_cost_usd_day: float = 0., **market) -> dict:
    """Explicit daily energy/operating-cost model (idle rig draws zero power).

    Auxiliary power is proportional to active rig load; fixed costs accrue even
    at zero uptime. Does not model capital expense, taxes or idle power.
    """
    tariff = _value("tariff", tariff, lower=0)
    uptime = _value("uptime", uptime, lower=0, upper=1)
    auxiliary = _value("auxiliary_power_fraction", auxiliary_power_fraction, lower=0)
    fixed = _value("fixed_cost_usd_day", fixed_cost_usd_day, lower=0)
    base = miner_margin(price, difficulty, tariff, rig, **market)
    rev = base["revenue_usd_day"] * uptime
    energy = base["kwh_day"] * uptime * (1 + auxiliary)
    cost = energy * tariff
    margin = rev - cost - fixed
    if not all(np.isfinite(v) for v in (rev, energy, cost, margin)):
        raise ValueError("non-finite operating scenario")
    be = (rev - fixed) / energy if energy and rev >= fixed else None
    if be is not None and not np.isfinite(be):
        raise ValueError("non-finite break-even tariff")
    return {"version": "operating-cost-v1", "revenue_usd_day": rev, "kwh_day": energy,
            "power_cost_usd_day": cost, "fixed_cost_usd_day": fixed,
            "margin_usd_day": margin, "breakeven_tariff_usd_kwh": be,
            "uptime": uptime, "auxiliary_power_fraction": auxiliary,
            "note": "Conditional static scenario, no forecast or investment recommendation."}


def path_risk(margins: np.ndarray) -> dict:
    """Monte Carlo sampling error with independent simulated paths as replicate units."""
    m = np.asarray(margins, dtype=float)
    if m.ndim != 2 or not m.size or not np.isfinite(m).all():
        raise ValueError("margins must be finite nonempty month-by-path array")
    months, n = m.shape
    loss = m < 0
    fraction = loss.mean(axis=0)
    first = np.where(loss.any(axis=0), np.argmax(loss, axis=0) + 1, months + 1)
    streak = np.zeros(n, dtype=int)
    longest = np.zeros(n, dtype=int)
    for row in loss:
        streak = np.where(row, streak + 1, 0)
        longest = np.maximum(longest, streak)

    def estimate(a) -> dict:
        return {"mean": float(np.mean(a)),
                "mc_standard_error": float(np.std(a, ddof=1) / np.sqrt(n)) if n > 1 else None}

    return {"version": "path-risk-v1", "n_independent_paths": n, "months": months,
            "loss_fraction": estimate(fraction),
            "any_loss": estimate(loss.any(axis=0)), "all_loss": estimate(loss.all(axis=0)),
            "first_loss_cdf": (np.cumsum(np.bincount(first, minlength=months + 2))[1:months + 1] / n).tolist(),
            "longest_loss_streak_months_quantiles": {
                str(q): float(np.quantile(longest, q)) for q in (0.1, 0.5, 0.9)},
            "note": "MC errors are conditional on fixed scenario assumptions; no market uncertainty or empirical coverage."}


def sensitivity_sweep(*, baseline: dict, variants: dict[str, dict]) -> dict:
    """Compare bounded scenario variants on the same seeded random draws.

    Only specified assumption overrides are accepted. Seed, horizon and path
    count cannot change, so reported differences refer to common random draws.
    """
    if not isinstance(variants, dict) or not 1 <= len(variants) <= 12:
        raise ValueError("provide 1–12 named scenario variants")
    h, n = baseline.get("horizon_months", 24), baseline.get("n_paths", 2000)
    if any(isinstance(v, bool) or not isinstance(v, Integral) or v < 1 for v in (h, n)):
        raise ValueError("horizon and path count must be positive integers")
    if h * n * (len(variants) + 1) > 3_000_000:
        raise ValueError("sweep exceeds total path-month resource budget")
    allowed = {"price", "difficulty", "tariff", "rig", "subsidy", "fee_share", "pool_fee",
               "volatility", "drift", "halving_month", "halving_diff_drop", "diff_trend",
               "diff_price_beta", "diff_shock_vol", "initial_price_log_return"}
    for name, overrides in variants.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(overrides, dict) or not overrides or not set(overrides) <= allowed:
            raise ValueError("scenario variants need names and only supported assumption overrides")
    base = simulate_miner(**baseline)

    def summarize(result):
        return {"loss_probability": result["loss_probability"], "any_loss": result["prob_any_month_loss"],
                "last_month_median_usd_day": result["quantiles"]["p50"][-1],
                "initial_margin_usd_day": result["margin"]["margin_usd_day"]}

    base_m = summarize(base)
    rows = {}
    for name, overrides in sorted(variants.items()):
        metrics = summarize(simulate_miner(**(baseline | overrides)))
        rows[name] = {"overrides": overrides, "metrics": metrics,
                      "difference_vs_baseline": {k: metrics[k] - base_m[k] for k in base_m}}
    return {"version": "common-seed-sensitivity-v1", "baseline_assumptions": base["assumptions"],
            "baseline": base_m, "variants": rows,
            "note": "Common-seed scenario comparisons; descriptive differences, not paired confidence intervals."}
