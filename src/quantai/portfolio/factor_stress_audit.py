"""Offline signed holdings stress and reverse-stress LP in stated base currency.

Linear factor responses are caller-specified, not estimated betas or nonlinear
revaluation. All named and optimized shocks share a declared bounded polytope.
No market action, account, actual valuation, scenario probability or clearance.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime

import numpy as np
from scipy.optimize import linprog

TOL = 1e-7
REQUIRED = {
    "schema",
    "data_scope",
    "source",
    "base_currency",
    "valuation_time",
    "max_mark_age_seconds",
    "cash_base",
    "positions",
    "factors",
    "joint_constraints",
    "scenarios",
    "loss_limit_nav_fraction",
    "liquidity_policy",
}


def _fields(row, keys):
    if type(row) is not dict or set(row) != keys:
        raise ValueError("exact documented factor stress fields required")


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ValueError(f"bounded {name} required")
    return value


def _num(value, name, bound=1e12):
    if type(value) not in {int, float}:
        raise ValueError(f"{name} must be a number")
    try:
        f = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} outside finite bounded range") from exc
    if not math.isfinite(f) or abs(f) > bound:
        raise ValueError(f"{name} outside finite bounded range")
    return f


def _ts(value):
    if type(value) is not str or "T" not in value:
        raise ValueError("explicit ISO timestamp with offset required")
    try:
        t = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("invalid timestamp") from exc
    if t.utcoffset() is None:
        raise ValueError("timestamp requires explicit UTC offset")
    return t


def _vec(row, n, name, bound=1e3):
    if type(row) is not list or len(row) != n:
        raise ValueError(f"{name} must match ordered factor axis")
    return np.asarray([_num(x, name, bound) for x in row])


def _list(value, lo, hi, name):
    if type(value) is not list or not lo <= len(value) <= hi:
        raise ValueError(f"{name} must have {lo}..{hi} entries")
    return value


def _reconcile(a, b):
    if not math.isclose(float(a), float(b), abs_tol=TOL, rel_tol=1e-10):
        raise ArithmeticError("signed decomposition did not reconcile")


def audit_factor_stress(spec):
    _fields(spec, REQUIRED)
    if spec["schema"] != "financial-factor-stress-input-v1" or spec[
        "data_scope"
    ] not in {"synthetic", "locally_authorized_research"}:
        raise ValueError(
            "explicit fictional or locally authorized research scope required"
        )
    source = _text(spec["source"], "source")
    currency = _text(spec["base_currency"], "base currency")
    cutoff = _ts(spec["valuation_time"])
    age = _num(spec["max_mark_age_seconds"], "max mark age", 1e9)
    if age < 0:
        raise ValueError("mark freshness cannot be negative")
    cash = _num(spec["cash_base"], "cash")
    lp = spec["liquidity_policy"]
    _fields(lp, {"basis", "participation_fraction", "max_adv_age_seconds"})
    if lp["basis"] != "declared_base_currency_daily_dollar_adv_proxy":
        raise ValueError("explicit daily dollar-ADV proxy basis required")
    participation = _num(lp["participation_fraction"], "participation fraction", 1)
    adv_age = _num(lp["max_adv_age_seconds"], "max ADV age", 1e9)
    if participation <= 0 or adv_age < 0:
        raise ValueError("positive participation and nonnegative ADV age required")
    factors = _list(spec["factors"], 1, 20, "factors")
    ids = []
    units = []
    bounds = []
    scales = []
    for f in factors:
        _fields(f, {"id", "unit", "lower", "upper", "severity_scale"})
        ident = _text(f["id"], "factor ID")
        if ident in ids:
            raise ValueError("duplicate factor ID")
        ids.append(ident)
        units.append(_text(f["unit"], "shock unit"))
        lo, hi, scale = (
            _num(f[k], k, 10) for k in ("lower", "upper", "severity_scale")
        )
        if not lo <= 0 <= hi or lo == hi or not 1e-5 <= scale <= 10:
            raise ValueError(
                "shock box must contain zero and have bounded positive severity scale"
            )
        bounds.append((lo, hi))
        scales.append(scale)
    n = len(ids)
    positions = []
    labels = set()
    exposures = []
    values = []
    liquidity = []
    for p in _list(spec["positions"], 1, 500, "positions"):
        _fields(
            p,
            {
                "id",
                "issuer",
                "sector",
                "currency",
                "marked_value_base",
                "mark_time",
                "mark_available_time",
                "classification_effective",
                "classification_available",
                "factor_response_per_unit",
                "daily_adv_base",
                "adv_observed_time",
                "adv_available_time",
            },
        )
        ident = _text(p["id"], "instrument ID")
        if ident in labels:
            raise ValueError("duplicate instrument identifier")
        labels.add(ident)
        mark, available, cls, cls_available = (
            _ts(p[k])
            for k in (
                "mark_time",
                "mark_available_time",
                "classification_effective",
                "classification_available",
            )
        )
        if (
            not mark <= available <= cutoff
            or (cutoff - mark).total_seconds() > age
            or not cls <= cutoff
            or not cls_available <= cutoff
        ):
            raise ValueError(
                "stale, future or not-yet-known mark or classification; withhold full stress report"
            )
        positions.append(
            {k: _text(p[k], k) for k in ("id", "issuer", "sector", "currency")}
        )
        value = _num(p["marked_value_base"], "signed marked base value")
        values.append(value)
        av = p["daily_adv_base"]
        if av is None:
            if (
                p["adv_observed_time"] is not None
                or p["adv_available_time"] is not None
            ):
                raise ValueError("missing ADV requires missing source clocks")
            state = "missing_adv"
            days = None
        else:
            av = _num(av, "daily base ADV proxy")
            if av < 0:
                raise ValueError("daily ADV cannot be negative")
            obs, ing = (_ts(p[k]) for k in ("adv_observed_time", "adv_available_time"))
            if not obs <= ing <= cutoff or (cutoff - obs).total_seconds() > adv_age:
                state = "stale_or_future_adv"
                days = None
            elif av == 0:
                state = "zero_adv"
                days = None
            else:
                days = abs(value) / (av * participation)
                if not math.isfinite(days):
                    raise ValueError("indicative liquidation horizon overflow")
                state = "computed_proxy"
        if value == 0:
            state = "no_position"
            days = 0.0
        liquidity.append(
            {
                "id": ident,
                "status": state,
                "absolute_marked_notional_base": abs(value),
                "fractional_adv_days": days,
                "whole_adv_days_ceiling": math.ceil(days) if days is not None else None,
            }
        )
        exposures.append(_vec(p["factor_response_per_unit"], n, "factor response"))
    values = np.asarray(values)
    loadings = np.asarray(exposures)
    nav = math.fsum(values.tolist() + [cash])
    if nav <= 1e-3 or not math.isfinite(nav):
        raise ValueError("positive complete marked base NAV required")
    weights = values / nav
    exposure = weights @ loadings
    if not np.isfinite(exposure).all() or np.max(np.abs(exposure)) > 1e8:
        raise ValueError("sensitivity outside bounded numerical domain")
    # Constrain all linear asset-return shocks to >= -100%. The approximation
    # does not infer contractual derivative pricing or portfolio loss ceilings.
    A = (-loadings).tolist()
    rhs = np.ones(len(values)).tolist()
    constraint_names = set()
    for row in _list(spec["joint_constraints"], 0, 50, "joint constraints"):
        _fields(row, {"id", "coefficients", "upper"})
        name = _text(row["id"], "joint constraint ID")
        upper = _num(row["upper"], "joint upper", 1e4)
        if name in constraint_names or upper < 0:
            raise ValueError("unique constraints with neutral shock feasible required")
        constraint_names.add(name)
        A.append(_vec(row["coefficients"], n, "joint coefficients").tolist())
        rhs.append(upper)
    A = np.asarray(A)
    rhs = np.asarray(rhs)
    lower = np.asarray([b[0] for b in bounds])
    upper = np.asarray([b[1] for b in bounds])

    def check(x):
        if (
            not np.isfinite(x).all()
            or (x < lower - TOL).any()
            or (x > upper + TOL).any()
            or (A @ x > rhs + TOL).any()
        ):
            raise ArithmeticError(
                "shock outside stated bounds/linear return/coupling constraints"
            )
        return x

    def scenario_report(name, x):
        check(x)
        asset_returns = loadings @ x
        factor_parts = values[:, None] * loadings * x[None, :]
        instrument = values * asset_returns
        total = float(instrument.sum())
        _reconcile(total, factor_parts.sum())
        groups = {}
        for axis in ("issuer", "sector", "currency"):
            parts = defaultdict(float)
            for row, v in zip(positions, instrument, strict=True):
                parts[row[axis]] += float(v)
            _reconcile(total, sum(parts.values()))
            groups[axis] = dict(sorted(parts.items()))
        _reconcile(total, nav * (exposure @ x))
        return {
            "id": name,
            "shock_by_factor": dict(zip(ids, map(float, x), strict=True)),
            "signed_pnl_base": total,
            "signed_loss_nav_fraction": -total / nav,
            "stressed_marked_nav_base": nav + total,
            "base_cash_pnl": 0.0,
            "instrument_pnl_base": dict(
                zip((p["id"] for p in positions), map(float, instrument), strict=True)
            ),
            "factor_pnl_base": dict(
                zip(ids, map(float, factor_parts.sum(axis=0)), strict=True)
            ),
            "pnl_by_classification_base": groups,
        }

    limit = _num(spec["loss_limit_nav_fraction"], "loss limit fraction", 5)
    if limit <= 0:
        raise ValueError("positive declared portfolio loss limit required")
    explicit = []
    names = set()
    for row in _list(spec["scenarios"], 0, 30, "named scenarios"):
        _fields(row, {"id", "shocks"})
        name = _text(row["id"], "scenario name")
        if name in names:
            raise ValueError("duplicate scenario")
        names.add(name)
        explicit.append(
            scenario_report(name, _vec(row["shocks"], n, "scenario shocks", 10))
        )
    worst = linprog(exposure, A_ub=A, b_ub=rhs, bounds=bounds, method="highs")
    if not worst.success or worst.x is None:
        raise ArithmeticError(
            f"worst-loss solver did not certify a candidate: {worst.status}"
        )
    worst_witness = scenario_report("maximum_modeled_loss", worst.x)
    maximum = float(-exposure @ worst.x)
    _reconcile(maximum, -worst.fun)
    # Reverse-stress LP: x is signed factor shock; t >= |x| auxiliaries.
    # Minimize sum(t_i/scale_i) subject to the loss breach and same polytope.
    if maximum < limit - TOL:
        reverse = {
            "status": "threshold_not_attainable_in_declared_polytope",
            "witness": None,
        }
    else:
        identity = np.eye(n)
        zeros = np.zeros_like(A)
        reverse_A = np.vstack(
            [
                np.hstack([A, zeros]),
                np.hstack([identity, -identity]),
                np.hstack([-identity, -identity]),
                np.concatenate([exposure, np.zeros(n)])[None, :],
            ]
        )
        reverse_b = np.concatenate([rhs, np.zeros(2 * n), [-limit]])
        obj = np.concatenate([np.zeros(n), 1 / np.asarray(scales)])
        solution = linprog(
            obj,
            A_ub=reverse_A,
            b_ub=reverse_b,
            bounds=bounds + [(0, None)] * n,
            method="highs",
        )
        if not solution.success or solution.x is None:
            raise ArithmeticError(
                f"reverse-stress solver did not produce feasible candidate: {solution.status}"
            )
        witness = scenario_report(
            "minimum_normalized_l1_threshold_shock", solution.x[:n]
        )
        if witness["signed_loss_nav_fraction"] < limit - TOL:
            raise ArithmeticError("reverse-stress solution did not meet loss limit")
        actual_severity = float(np.sum(np.abs(solution.x[:n]) / np.asarray(scales)))
        _reconcile(actual_severity, solution.fun)
        reverse = {
            "status": "solver_candidate_with_reconciled_constraints",
            "normalized_l1_severity": actual_severity,
            "witness": witness,
        }
    return {
        "schema": "financial-factor-stress-report-v1",
        "data_scope": spec["data_scope"],
        "private_source_declaration": source,
        "source_rights_status": "caller_declaration_not_certified",
        "base_currency": currency,
        "valuation_time": spec["valuation_time"],
        "marked_nav_base": nav,
        "cash_base": cash,
        "long_market_value_base": float(np.maximum(values, 0).sum()),
        "short_market_value_absolute_base": float(-np.minimum(values, 0).sum()),
        "net_security_exposure_nav_fraction": float(weights.sum()),
        "gross_security_exposure_nav_fraction": float(np.abs(weights).sum()),
        "factor_units": dict(zip(ids, units, strict=True)),
        "signed_factor_pnl_base_per_unit": dict(
            zip(ids, map(float, exposure * nav), strict=True)
        ),
        "named_scenarios": explicit,
        "maximum_modeled_loss_within_polytope": worst_witness,
        "loss_limit_nav_fraction": limit,
        "reverse_stress": reverse,
        "liquidity_horizon_proxy": {
            "basis": lp["basis"],
            "participation_fraction": participation,
            "positions": liquidity,
            "unsupported_active_positions": sum(
                x["fractional_adv_days"] is None for x in liquidity
            ),
            "unsupported_absolute_notional_base": sum(
                x["absolute_marked_notional_base"]
                for x in liquidity
                if x["fractional_adv_days"] is None
            ),
            "complete_parallel_days_ceiling": max(
                x["whole_adv_days_ceiling"] for x in liquidity
            )
            if all(x["whole_adv_days_ceiling"] is not None for x in liquidity)
            else None,
            "scope": "absolute signed marks divided by stipulated fraction of dated daily ADV; simultaneous independent hypothetical capacity, not fillability or calendar days",
        },
        "interpretation": [
            "Explicit signed base-currency marks; issuer/sector/currency declarations and availability not authenticated.",
            "Cash fixed in base currency. Currency groups classify positions; FX responses, if any, must be included in the declared factor loadings only.",
            "All P&L is conditional linear mark-to-model sensitivity, not realized P&L or nonlinear derivative repricing.",
            "Joint linear constraints restrict compatible shocks, not observed correlations or probabilities.",
            "Finite LP candidate checked within absolute 1e-7 tolerance; numerical solver status is not universal loss certification.",
            "Normalized L1 severity depends on caller-selected units and scales; not probability or a recommended trade.",
            "The liquidity horizon is an indicative notional/ADV proxy; shared and stressed capacity, actual queues, halts, holding restrictions and executable prices are not established.",
            "No leverage feasibility, borrowed-stock availability, collateral, account or execution assumption is satisfied by this model.",
        ],
    }
