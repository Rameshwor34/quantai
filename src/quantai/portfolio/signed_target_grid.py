"""Separately governed fictional signed risky target grid, not execution.

Preserves native long-only methods. Enumerates a small fixed signed normalized
equity grid with exact prior variance, restricted short proceeds, posted
collateral, explicitly stipulated debt and dated hypothetical borrow caps.
No actual borrow, margin, financing, orders, holdings or recommendations.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from collections import Counter
from datetime import timedelta
from fractions import Fraction

from quantai.multicurrency.model import (
    array,
    bounded_int,
    canonical,
    clock,
    fields,
    rational,
    sha,
    strict_json,
    symbol,
)
from quantai.portfolio.discrete_lot_frontier import _covariance, _variance
from quantai.portfolio.financing_exposure import (
    RATE_FIELDS,
    WITHIN,
)
from quantai.portfolio.financing_exposure import SCHEMA as BOOK_SCHEMA
from quantai.portfolio.financing_exposure import audit as audit_book

SCHEMA = "quantai-fictional-signed-target-grid-v1"
BPS = 10_000
MAX_GRID = 50_000
MAX_ASSETS = 6


def _id(x):
    symbol(x)
    if not x.startswith("FICT_"):
        raise ValueError("fictional asset ID required")
    return x


def _receipt(v):
    if type(v) is not str or not re.fullmatch(r"[a-f0-9]{64}", v):
        raise ValueError("declared source receipt SHA-256 required")
    return v


def _z(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _b(v, name, lo=0, hi=BPS):
    return bounded_int(v, name, lo, hi)


def _borrow(asset, at, age):
    b = asset["borrow"]
    if b is None:
        return 0, "missing_stipulated_borrow_claim"
    fields(b, {"status", "maximum_short_weight_bps", "source_at", "observed_at", "receipt_sha256"})
    src, obs = clock(b["source_at"]), clock(b["observed_at"])
    _receipt(b["receipt_sha256"])
    if src > obs:
        raise ValueError("borrow observation precedes claimed source event")
    status, cap = b["status"], b["maximum_short_weight_bps"]
    if status == "available":
        _b(cap, "declared hypothetical short cap")
    elif status == "unavailable":
        if type(cap) is not int or cap != 0:
            raise ValueError("unavailable borrow cap must be zero")
    elif status == "unknown":
        if cap is not None:
            raise ValueError("unknown borrow cap must be null")
    else:
        raise ValueError("unsupported declared borrow status")
    if obs >= at:
        return 0, "not_strictly_prior_observed"
    if (at - src).total_seconds() > age:
        return 0, "stale_stipulated_borrow_claim"
    if status != "available":
        return 0, "declared_" + status
    return min(asset["short_cap_bps"], cap), "prior_stipulated_cap_only"


def _parse(d):
    fields(
        d,
        {
            "schema",
            "classification",
            "base_currency",
            "decision_at",
            "assets",
            "prior",
            "mandate",
            "carry",
            "reference",
            "stress_diagnostics",
        },
    )
    if (
        d["schema"] != SCHEMA
        or d["classification"] != "fictional_signed_normalized_equity"
        or d["base_currency"] != "USD"
    ):
        raise ValueError("separate fictional signed USD-reference target scope required")
    at = clock(d["decision_at"])
    p = fields(
        d["mandate"],
        {
            "effective_at",
            "observed_at",
            "receipt_sha256",
            "grid_step_bps",
            "maximum_candidates",
            "gross_min_bps",
            "gross_max_bps",
            "net_min_bps",
            "net_max_bps",
            "minimum_free_cash_bps",
            "maximum_debt_bps",
            "debt_grid_bps",
            "short_collateral_ratio_bps",
            "restricted_proceeds_eligible_bps",
            "posted_collateral_eligible_bps",
            "max_borrow_age_seconds",
        },
    )
    if clock(p["effective_at"]) > at or clock(p["observed_at"]) >= at:
        raise ValueError("mandate must be effective and strictly prior observed")
    _receipt(p["receipt_sha256"])
    step = _b(p["grid_step_bps"], "signed grid step", 1, BPS)
    if BPS % step:
        raise ValueError("explicit step must divide normalized equity axis")
    _b(p["maximum_candidates"], "complete grid candidate bound", 1, MAX_GRID)
    _b(p["gross_min_bps"], "gross floor", 0, 3 * BPS)
    _b(p["gross_max_bps"], "gross cap", p["gross_min_bps"], 3 * BPS)
    _b(p["net_min_bps"], "net floor", -3 * BPS, 3 * BPS)
    _b(p["net_max_bps"], "net cap", p["net_min_bps"], 3 * BPS)
    _b(p["minimum_free_cash_bps"], "free cash floor", 0, 2 * BPS)
    _b(p["maximum_debt_bps"], "debt cap", 0, BPS)
    for k in ("restricted_proceeds_eligible_bps", "posted_collateral_eligible_bps"):
        _b(p[k], k)
    _b(p["short_collateral_ratio_bps"], "stipulated short collateral ratio", 0, 5 * BPS)
    age = _b(p["max_borrow_age_seconds"], "max borrow claim age seconds", 1, 31 * 86400)
    debts = array(p["debt_grid_bps"], 12, minimum=1)
    for x in debts:
        _b(x, "explicit hypothetical debt choice", 0, p["maximum_debt_bps"])
        if x % step:
            raise ValueError("debt grid must align to declared step")
    if debts != sorted(set(debts)) or debts[0] != 0:
        raise ValueError("unique sorted debt choices beginning at no debt required")
    assets = {}
    for a in array(d["assets"], MAX_ASSETS, minimum=2):
        fields(a, {"id", "long_cap_bps", "short_cap_bps", "borrow"})
        k = _id(a["id"])
        if k in assets:
            raise ValueError("duplicate fictional asset")
        _b(a["long_cap_bps"], "long cap")
        _b(a["short_cap_bps"], "short cap")
        cap, status = _borrow(a, at, age)
        assets[k] = {
            "long_cap_bps": a["long_cap_bps"],
            "declared_short_cap_bps": a["short_cap_bps"],
            "admitted_stipulated_short_cap_bps": cap,
            "borrow_status": status,
            "prior_observed_stipulated_claim": (
                a["borrow"] if a["borrow"] is not None and clock(a["borrow"]["observed_at"]) < at else None
            ),
        }
    names = sorted(assets)
    stress_ids = set()
    for stress in array(d["stress_diagnostics"], 8):
        fields(
            stress,
            {
                "id",
                "observed_at",
                "receipt_sha256",
                "mark_shocks_bps",
                "short_collateral_ratio_bps",
                "restricted_proceeds_eligible_bps",
                "posted_collateral_eligible_bps",
            },
        )
        ident = symbol(stress["id"])
        if ident == "BASE" or ident in stress_ids or clock(stress["observed_at"]) >= at:
            raise ValueError("unique strictly prior stipulated stress diagnostic required")
        stress_ids.add(ident)
        _receipt(stress["receipt_sha256"])
        fields(stress["mark_shocks_bps"], set(names))
        for value in stress["mark_shocks_bps"].values():
            _b(value, "stipulated positive mark multiplier shock", -9999, 100000)
        _b(stress["short_collateral_ratio_bps"], "stipulated stressed collateral ratio", 0, 5 * BPS)
        for k in ("restricted_proceeds_eligible_bps", "posted_collateral_eligible_bps"):
            _b(stress[k], k)
    carry = fields(
        d["carry"],
        {
            "free_period_rate_bps",
            "restricted_period_rate_bps",
            "posted_period_rate_bps",
            "debt_period_rate_bps",
            "borrow_period_rate_bps",
        },
    )
    for k in ("free_period_rate_bps", "restricted_period_rate_bps", "posted_period_rate_bps"):
        _b(carry[k], k, -9999, BPS)
    _b(carry["debt_period_rate_bps"], "stipulated debt period rate")
    fields(carry["borrow_period_rate_bps"], set(names))
    for v in carry["borrow_period_rate_bps"].values():
        _b(v, "stipulated borrow period rate")
    ref = fields(d["reference"], {"weights_bps", "debt_bps"})
    fields(ref["weights_bps"], set(names))
    for v in ref["weights_bps"].values():
        _b(v, "reference signed weight", -BPS, BPS)
    _b(ref["debt_bps"], "reference debt", 0, BPS)
    prior = fields(
        d["prior"],
        {
            "return_basis",
            "first_start_at",
            "period_seconds",
            "expected_count",
            "max_end_to_decision_seconds",
            "rows",
        },
    )
    if prior["return_basis"] != "fictional_common_currency_simple_total_return_bps":
        raise ValueError("explicit common fictional return basis required")
    start = clock(prior["first_start_at"])
    seconds = _b(prior["period_seconds"], "regular declared return horizon seconds", 60, 7 * 86400)
    max_gap = _b(prior["max_end_to_decision_seconds"], "last label freshness seconds", 1, 31 * 86400)
    count = _b(prior["expected_count"], "exact prior count", 3, 512)
    rows = array(prior["rows"], count, minimum=count)
    values = []
    last_obs = None
    for i, row in enumerate(rows):
        fields(row, {"start_at", "end_at", "observed_at", "returns_bps", "receipt_sha256"})
        a, b, obs = (clock(row[k]) for k in ("start_at", "end_at", "observed_at"))
        if a != start + timedelta(seconds=i * seconds) or b != a + timedelta(seconds=seconds):
            raise ValueError("incomplete native regular prior return support")
        if not b <= obs < at or (last_obs is not None and obs <= last_obs):
            raise ValueError("outcome observation must be ordered, complete and strictly before decision")
        last_obs = obs
        _receipt(row["receipt_sha256"])
        fields(row["returns_bps"], set(names))
        values.append(
            [_b(row["returns_bps"][k], "declared prior simple return bp", -9999, 100000) for k in names]
        )
    if not 0 < (at - b).total_seconds() <= max_gap:
        raise ValueError("prior return end lacks declared decision freshness")
    return names, assets, values, p, carry, at


def _covariance_exact(values):
    n, m = len(values), len(values[0])
    sums = [sum(row[i] for row in values) for i in range(m)]
    centered = [[n * row[j] - sums[j] for j in range(m)] for row in values]
    numer = [[sum(row[i] * row[j] for row in centered) for j in range(m)] for i in range(m)]
    den = n * n * (n - 1) * BPS * BPS
    cov = [[Fraction(q, den) for q in row] for row in numer]
    # Reuse the existing independent exact rational sample covariance.
    reference = _covariance([[Fraction(v, BPS) for v in row] for row in values])
    if cov != reference:
        raise ArithmeticError("independent exact prior covariance differs")
    means = [Fraction(v, n * BPS) for v in sums]
    return numer, den, cov, means


def _finance(weights, debt, names, assets, p):
    L = sum(max(w, 0) for w in weights)
    S = sum(max(-w, 0) for w in weights)
    gross, net = L + S, L - S
    issues = []
    if not p["gross_min_bps"] <= gross <= p["gross_max_bps"]:
        issues.append("gross_outside_declared_range")
    if not p["net_min_bps"] <= net <= p["net_max_bps"]:
        issues.append("net_outside_declared_range")
    if debt not in p["debt_grid_bps"] or debt > p["maximum_debt_bps"]:
        issues.append("debt_not_stipulated_grid_choice")
    for k, w in zip(names, weights, strict=True):
        a = assets[k]
        if w % p["grid_step_bps"]:
            issues.append("weight_off_grid:" + k)
        if not -a["admitted_stipulated_short_cap_bps"] <= w <= a["long_cap_bps"]:
            issues.append("signed_name_or_short_availability_cap:" + k)
    # All proceeds from stipulated shorts are a separate restricted
    # asset, never available cash. Only their eligible portion enters
    # the explicit collateral inequality.
    gap = max(0, S * (p["short_collateral_ratio_bps"] - p["restricted_proceeds_eligible_bps"]))
    h = p["posted_collateral_eligible_bps"]
    if gap and not h:
        posted = None
        issues.append("no_finite_posted_cash_at_zero_eligibility")
    else:
        posted = 0 if gap == 0 else (gap + h - 1) // h
        if posted * h < gap or (posted > 0 and (posted - 1) * h >= gap):
            raise ArithmeticError("minimum posted collateral rounding check failed")
    free = None if posted is None else BPS + debt - L - posted
    eligible = (
        None if posted is None else Fraction(S * p["restricted_proceeds_eligible_bps"] + posted * h, BPS)
    )
    required = Fraction(S * p["short_collateral_ratio_bps"], BPS)
    if posted is not None:
        if free < p["minimum_free_cash_bps"] or free < 0:
            issues.append("free_cash_floor_or_funding_deficit")
        if eligible < required:
            raise ArithmeticError("constructed collateral violates exact floor")
        if L + free + S + posted - S - debt != BPS:
            raise ArithmeticError("signed equity cash/debt identity differs")
    return {
        "weights_bps": dict(zip(names, weights, strict=True)),
        "normalized_equity_bps": BPS,
        "long_bps": L,
        "short_liability_bps": S,
        "gross_bps": gross,
        "net_bps": net,
        "debt_principal_bps": debt,
        "restricted_short_proceeds_bps": S,
        "minimum_posted_collateral_bps": posted,
        "free_cash_bps": free,
        "eligible_collateral_bps": rational(eligible),
        "required_collateral_bps": rational(required),
        "feasible": not issues,
        "violations": issues,
    }


def _score(weights, numer, den):
    n = len(weights)
    score = sum(weights[i] * weights[j] * numer[i][j] for i in range(n) for j in range(n))
    if score < 0:
        raise ArithmeticError("exact covariance quadratic unexpectedly negative")
    return score, Fraction(score, den * BPS * BPS)


def _enrich(row, names, numer, den, cov, means, carry):
    if not row["feasible"]:
        return {
            **row,
            "prior_period_variance": None,
            "signed_component_variance": None,
            "signed_variance_shares": None,
            "prior_mean_risky_return": None,
            "stipulated_period_financing_carry": None,
            "prior_mean_plus_stipulated_carry_diagnostic": None,
        }
    weights = tuple(row["weights_bps"][k] for k in names)
    _, variance = _score(weights, numer, den)
    w = [Fraction(v, BPS) for v in weights]
    if variance != _variance(w, cov):
        raise ArithmeticError("selected exact variance does not reconcile to existing direct calculation")
    risky_mean = sum((a * b for a, b in zip(w, means, strict=True)), Fraction(0))
    components = [w[i] * sum((cov[i][j] * w[j] for j in range(len(w))), Fraction(0)) for i in range(len(w))]
    if sum(components, Fraction(0)) != variance:
        raise ArithmeticError("signed component variance identity differs")
    component_map = dict(zip(names, (rational(q) for q in components), strict=True))
    variance_shares = (
        dict(zip(names, (rational(q / variance) for q in components), strict=True)) if variance > 0 else None
    )
    components = {
        "free_cash": Fraction(row["free_cash_bps"] * carry["free_period_rate_bps"], BPS**2),
        "restricted_proceeds": Fraction(
            row["restricted_short_proceeds_bps"] * carry["restricted_period_rate_bps"], BPS**2
        ),
        "posted_collateral": Fraction(
            row["minimum_posted_collateral_bps"] * carry["posted_period_rate_bps"], BPS**2
        ),
        "debt_expense_negative": Fraction(-row["debt_principal_bps"] * carry["debt_period_rate_bps"], BPS**2),
        "borrow_expense_negative": Fraction(
            -sum(
                max(-q, 0) * carry["borrow_period_rate_bps"][k] for k, q in zip(names, weights, strict=True)
            ),
            BPS**2,
        ),
    }
    net = sum(components.values(), Fraction(0))
    return {
        **row,
        "prior_period_variance": rational(variance),
        "signed_component_variance": component_map,
        "signed_variance_shares": variance_shares,
        "prior_mean_risky_return": rational(risky_mean),
        "stipulated_period_financing_carry": {k: rational(v) for k, v in components.items()}
        | {"net": rational(net)},
        "prior_mean_plus_stipulated_carry_diagnostic": rational(risky_mean + net),
    }


def _book_witness(row, at, p, stresses):
    """Independent B21 reconciliation of one abstract normalized point only."""
    if not row["feasible"]:
        return None
    src, obs = _z(at - timedelta(seconds=2)), _z(at - timedelta(seconds=1))
    clock_pair = {"source_at": src, "observed_at": obs}
    positions = []
    shorts = {}
    for k, w in row["weights_bps"].items():
        if not w:
            continue
        mark = {
            "minor_per_unit": 1,
            "basis": "long_asset_reference" if w > 0 else "short_cover_reference",
            **clock_pair,
        }
        borrow = None if w > 0 else {"outstanding_units": -w, "recalled_units": 0, **clock_pair}
        positions.append({"instrument": k, "units": w, "mark": mark, "borrow": borrow})
        if w < 0:
            shorts[k] = 0
    case = {
        "schema": BOOK_SCHEMA,
        "classification": "fictional_fixed_opening_book",
        "base_currency": "USD",
        "minor_digits": 2,
        "valuation_at": _z(at),
        "max_age_seconds": 60,
        "opening_claim": {**clock_pair, "coverage": "complete_declared_scope"},
        "balances": {
            "free_minor": row["free_cash_bps"],
            "reserved_minor": 0,
            "restricted_short_proceeds_minor": row["restricted_short_proceeds_bps"],
            "posted_collateral_minor": row["minimum_posted_collateral_bps"],
            "receivable_minor": 0,
            "payable_minor": 0,
            "debt_principal_minor": row["debt_principal_bps"],
            "accrued_costs_payable_minor": 0,
        },
        "positions": positions,
        "scenarios": [
            {
                "id": "BASE",
                "horizon_days": 0,
                "day_count": "ACT/360",
                "mark_shocks_bps": {x["instrument"]: 0 for x in positions},
                "annual_rates_bps": dict.fromkeys(RATE_FIELDS, 0),
                "borrow_annual_bps": shorts,
                "posted_collateral_eligible_bps": p["posted_collateral_eligible_bps"],
                "restricted_proceeds_eligible_bps": p["restricted_proceeds_eligible_bps"],
                "short_collateral_ratio_bps": p["short_collateral_ratio_bps"],
                "gross_cap_bps": p["gross_max_bps"],
                "net_min_bps": p["net_min_bps"],
                "net_max_bps": p["net_max_bps"],
                "debt_to_equity_cap_bps": p["maximum_debt_bps"],
                "minimum_free_cash_minor": p["minimum_free_cash_bps"],
            }
        ],
    }
    # Independent valuation-only terminal stress on the fixed constructed
    # target, not an extra optimization constraint or liquidation policy.
    for stress in stresses:
        case["scenarios"].append(
            {
                **case["scenarios"][0],
                "id": stress["id"],
                "mark_shocks_bps": {
                    x["instrument"]: stress["mark_shocks_bps"][x["instrument"]] for x in positions
                },
                "posted_collateral_eligible_bps": stress["posted_collateral_eligible_bps"],
                "restricted_proceeds_eligible_bps": stress["restricted_proceeds_eligible_bps"],
                "short_collateral_ratio_bps": stress["short_collateral_ratio_bps"],
            }
        )
    r = audit_book(canonical(case))
    base = r["scenarios"][0]
    expected = {
        "equity_nav_minor": BPS,
        "long_market_value_minor": row["long_bps"],
        "short_marked_liability_minor": row["short_liability_bps"],
        "gross_risky_exposure_minor": row["gross_bps"],
        "net_risky_exposure_minor": row["net_bps"],
        "free_cash_available_minor": row["free_cash_bps"],
    }
    if (
        any(base[k] != rational(v) for k, v in expected.items())
        or base["eligible_collateral_minor"] != row["eligible_collateral_bps"]
        or base["required_collateral_minor"] != row["required_collateral_bps"]
        or base["gross_risky_exposure_to_equity"] != rational(Fraction(row["gross_bps"], BPS))
        or base["net_risky_exposure_to_equity"] != rational(Fraction(row["net_bps"], BPS))
        or base["debt_principal_to_equity"] != rational(Fraction(row["debt_principal_bps"], BPS))
        or base["overall_status"] != WITHIN
    ):
        raise ArithmeticError("normalized signed book does not reconcile to separate native B21 review")
    diagnostics = []
    for stress, report in zip(stresses, r["scenarios"][1:], strict=True):
        equity = BPS + sum(
            Fraction(w * stress["mark_shocks_bps"][k], BPS) for k, w in row["weights_bps"].items()
        )
        if report["id"] != stress["id"] or report["equity_nav_minor"] != rational(equity):
            raise ArithmeticError("independent fixed-target terminal shock equity differs")
        diagnostics.append(
            {
                "id": stress["id"],
                **{
                    k: report[k]
                    for k in (
                        "equity_nav_minor",
                        "long_market_value_minor",
                        "short_marked_liability_minor",
                        "gross_risky_exposure_minor",
                        "net_risky_exposure_minor",
                        "gross_risky_exposure_to_equity",
                        "net_risky_exposure_to_equity",
                        "debt_principal_to_equity",
                        "eligible_collateral_minor",
                        "required_collateral_minor",
                        "collateral_shortfall_minor",
                        "free_cash_available_minor",
                        "hypothetical_cash_only_call",
                        "constraint_status",
                        "overall_status",
                    )
                },
                "scope": "post-selection instantaneous stipulated mark and eligibility stress only; no reoptimization, call, transfer or liquidation performed",
            }
        )
    return {
        "constructed_fictional_book_receipt_sha256": r["receipt_sha256"],
        "normalized_equity_minor": BPS,
        "base_B21_stipulated_constraints_within": True,
        "post_selection_stress_diagnostics": diagnostics,
        "scope": "abstract normalized target valuation witness, no actual opening positions, debt or loan created",
    }


def audit(raw: bytes):
    d = strict_json(raw)
    names, assets, values, p, carry, at = _parse(d)
    numer, den, cov, means = _covariance_exact(values)
    step = p["grid_step_bps"]
    # Stable canonical order for both risk computation and exact tie-break.
    axes = [
        range(
            -(assets[k]["admitted_stipulated_short_cap_bps"] // step) * step,
            (assets[k]["long_cap_bps"] // step) * step + 1,
            step,
        )
        for k in names
    ]
    grid_count = math.prod(len(a) for a in axes) * len(p["debt_grid_bps"])

    def point(weights, debt):
        row = _enrich(_finance(weights, debt, names, assets, p), names, numer, den, cov, means, carry)
        row["separate_B21_normalized_book_witness"] = _book_witness(row, at, p, d["stress_diagnostics"])
        return row

    reference = point(tuple(d["reference"]["weights_bps"][k] for k in names), d["reference"]["debt_bps"])
    cash = point(tuple(0 for _ in names), 0)
    feasible = 0
    long_only = 0
    excluded = Counter()
    seen = 0
    best = None
    best_key = None
    best_long = None
    long_key = None
    max_feasible_score = None
    feasible_debt_counts = Counter()
    status = "withheld_grid_above_declared_bound"
    if grid_count <= p["maximum_candidates"]:
        for weights in itertools.product(*axes):
            for debt in p["debt_grid_bps"]:
                seen += 1
                row = _finance(weights, debt, names, assets, p)
                if not row["feasible"]:
                    excluded.update(row["violations"])
                    continue
                feasible += 1
                score, _ = _score(weights, numer, den)
                feasible_debt_counts[debt] += 1
                max_feasible_score = score if max_feasible_score is None else max(max_feasible_score, score)
                key = (score, debt, row["gross_bps"], weights)
                if best_key is None or key < best_key:
                    best_key, best = key, row
                if all(w >= 0 for w in weights):
                    long_only += 1
                    if long_key is None or key < long_key:
                        long_key, best_long = key, row
        if seen != grid_count:
            raise ArithmeticError("incomplete declared grid enumeration")
        status = (
            "complete_grid_minimum_prior_variance"
            if best is not None
            else "no_feasible_target_on_complete_grid"
        )

    def finalize(row):
        if row is None:
            return None
        x = _enrich(row, names, numer, den, cov, means, carry)
        x["separate_B21_normalized_book_witness"] = _book_witness(x, at, p, d["stress_diagnostics"])
        return x

    body = {
        "schema": SCHEMA + "-report",
        "fixture_file_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "Fictional normalized signed risky weight targets only. No actual positions, trades, borrow, lender or security recommendation.",
        "decision_at": d["decision_at"],
        "assets": assets,
        "canonical_asset_axis": names,
        "prior_support": {
            "first_start_at": d["prior"]["first_start_at"],
            "last_end_at": d["prior"]["rows"][-1]["end_at"],
            "last_observed_at": d["prior"]["rows"][-1]["observed_at"],
            "complete_count": len(values),
            "period_seconds": d["prior"]["period_seconds"],
            "prior_rows_sha256": sha(d["prior"]["rows"]),
            "sample_covariance_fraction_squared": [[rational(v) for v in row] for row in cov],
            "sample_mean_fraction": dict(zip(names, (rational(v) for v in means), strict=True)),
            "independent_exact_covariance_reconciliation": True,
        },
        "stipulated_mandate": p,
        "stipulated_carry": carry,
        "stipulated_post_selection_stress": d["stress_diagnostics"],
        "enumeration": {
            "declared_grid_candidate_count": grid_count,
            "enumerated_count": seen,
            "feasible_count": feasible if seen else None,
            "long_only_feasible_count": long_only if seen else None,
            "feasible_count_by_stipulated_debt_bps": {
                str(k): feasible_debt_counts[k] for k in p["debt_grid_bps"]
            }
            if seen
            else None,
            "maximum_feasible_prior_period_variance": rational(Fraction(max_feasible_score, den * BPS * BPS))
            if max_feasible_score is not None
            else None,
            "violation_counts_not_mutually_exclusive": dict(sorted(excluded.items())),
        },
        "status": status,
        "minimum_prior_variance_signed_grid_target": finalize(best),
        "minimum_prior_variance_long_only_subset_same_mandate": finalize(best_long),
        "explicit_reference": reference,
        "all_cash_zero_debt_comparator": cash,
        "limitations": [
            "Finite signed grid only, objective is exact sample-period variance, not a prospective risk or economic optimum. Tie-break lower debt, lower gross then canonical vector.",
            "Gross floor and net bounds are explicit fictional mandate, not recommended exposure; unavailable borrow disables short candidates without inferring real supply.",
            "Normalized free cash is not buying power; restricted short proceeds never fund longs/collateral except their explicitly eligible reference contribution.",
            "Debt/collateral/borrow assumptions and period rates are stipulated, not actual loans, broker terms or legal authorization.",
            "The independent constructed B21 book checks base feasibility and post-selection instantaneous mark/haircut shock diagnostics. Stresses do not change the grid objective or imply an executable margin action.",
            "No lot/execution/inventory transition, derivative notional, tax, settlement, market impact or real account activity. Existing long-only engine unchanged.",
        ],
        "actual_trade_borrow_or_transfer_performed": False,
    }
    return {**body, "receipt_sha256": sha(body)}
