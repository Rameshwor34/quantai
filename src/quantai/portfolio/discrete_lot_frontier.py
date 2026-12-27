"""Exact bounded discrete cash-funded portfolio frontier (research only).

Enumerate whole-lot final holdings under fixed prior return support, benchmark
and dated mandate. Money/cost/weights/covariance are exact rationals; covariance
tracking volatility is sample-period descriptive, not realized prospective risk.
No broker, actual trade, liquidity guarantee or scalable universal optimizer.
"""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction

MAX_ASSETS = 6
MAX_CANDIDATES = 50_000
MAX_MINOR = 10**12
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{1,10})?\Z")
REQUIRED = {
    "schema",
    "source",
    "data_scope",
    "currency",
    "decision_time",
    "opening_cash_minor",
    "max_quote_age_seconds",
    "assets",
    "benchmark",
    "prior_returns",
    "mandate",
    "cost_budget_bp_grid",
}


def _fields(x, keys):
    if type(x) is not dict or set(x) != keys:
        raise ValueError("exact documented discrete portfolio fields required")


def _text(x, name):
    if type(x) is not str or not x.strip() or len(x) > 150:
        raise ValueError(f"bounded {name} required")
    return x


def _int(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"{name} must be integer in [{lo},{hi}]")
    return x


def _fraction(x, lo, hi, name):
    if type(x) is not str or not DECIMAL.fullmatch(x):
        raise ValueError(f"{name} requires bounded plain decimal text")
    q = Fraction(x)
    if not lo <= q <= hi:
        raise ValueError(f"{name} outside declared domain")
    return q


def _ts(x):
    if (
        type(x) is not str
        or "T" not in x
        or not (x.endswith("Z") or x.endswith("+00:00"))
    ):
        raise ValueError("explicit UTC timestamp required")
    return datetime.fromisoformat(x)


def _ceil(x):
    return -(-x.numerator // x.denominator)


def _ceil_sqrt(x):
    # Exact ceiling of sqrt(nonnegative rational); no rounded binary
    # float may reduce modeled required cash by a minor currency unit.
    if x < 0:
        raise ArithmeticError("negative squared impact")
    i = math.isqrt(x.numerator // x.denominator)
    return i + (i * i * x.denominator < x.numerator)


def _cost(asset, lot_count):
    trade = abs(lot_count - asset["opening"])
    notional = trade * asset["lot_mark"]
    if not trade:
        return (0, 0, 0, 0, 0)
    fee = asset["fixed_fee"] + trade * asset["per_lot_fee"]
    spread = _ceil(Fraction(notional) * asset["half_spread_bp"] / 10_000)
    # notional * kappa * sigma * sqrt(notional/ADV)
    impact = _ceil_sqrt(
        (asset["kappa"] * asset["sigma"]) ** 2 * Fraction(notional**3, asset["adv"])
    )
    return notional, fee, spread, impact, fee + spread + impact


def _rational(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def _covariance(rows):
    n = len(rows)
    m = len(rows[0])
    means = [sum((r[j] for r in rows), Fraction(0)) / n for j in range(m)]
    return [
        [
            sum(((r[i] - means[i]) * (r[j] - means[j]) for r in rows), Fraction(0))
            / (n - 1)
            for j in range(m)
        ]
        for i in range(m)
    ]


def _variance(active, cov):
    v = sum(
        (
            active[i] * active[j] * cov[i][j]
            for i in range(len(active))
            for j in range(len(active))
        ),
        Fraction(0),
    )
    if v < 0:
        raise ArithmeticError("exact sample covariance gave negative tracking variance")
    return v


def audit_discrete_portfolio(spec):
    _fields(spec, REQUIRED)
    if spec["schema"] != "financial-discrete-portfolio-input-v1" or spec[
        "data_scope"
    ] not in {"synthetic", "locally_authorized_research"}:
        raise ValueError(
            "explicit fictional or locally authorized research scope required"
        )
    source = _text(spec["source"], "source")
    currency = _text(spec["currency"], "currency")
    decision = _ts(spec["decision_time"])
    quote_age = _int(spec["max_quote_age_seconds"], 0, 10**9, "maximum mark age")
    cash = _int(spec["opening_cash_minor"], 0, MAX_MINOR, "opening free cash")
    if type(spec["assets"]) is not list or not 1 <= len(spec["assets"]) <= MAX_ASSETS:
        raise ValueError(
            f"bounded enumeration supports 1..{MAX_ASSETS} securities only"
        )
    assets = []
    names = set()
    for x in spec["assets"]:
        _fields(
            x,
            {
                "id",
                "issuer",
                "lot_units",
                "opening_lots",
                "mark_minor_per_unit",
                "mark_time",
                "mark_available_time",
                "issuer_effective_time",
                "issuer_available_time",
                "adv_minor",
                "sigma_fraction",
                "liquidity_observed_time",
                "liquidity_available_time",
                "fixed_order_fee_minor",
                "fee_minor_per_lot",
                "half_spread_bp",
                "impact_kappa",
            },
        )
        ident = _text(x["id"], "security ID")
        if ident in names or ident == "CASH":
            raise ValueError("unique security IDs distinct from cash required")
        names.add(ident)
        mark, known, issuer_effective, issuer_known, liq, liq_known = (
            _ts(x[k])
            for k in (
                "mark_time",
                "mark_available_time",
                "issuer_effective_time",
                "issuer_available_time",
                "liquidity_observed_time",
                "liquidity_available_time",
            )
        )
        if (
            not mark <= known <= decision
            or not liq <= liq_known <= decision
            or (decision - mark).total_seconds() > quote_age
            or (decision - liq).total_seconds() > quote_age
            or issuer_effective > decision
            or issuer_known > decision
        ):
            raise ValueError(
                "future, unavailable or stale market input or classification; no target candidate"
            )
        lot_units = _int(x["lot_units"], 1, 10**8, "whole units per lot")
        p = _int(x["mark_minor_per_unit"], 1, MAX_MINOR, "marked minor units per unit")
        lot_mark = p * lot_units
        if lot_mark > MAX_MINOR:
            raise ValueError("lot mark exceeds bounded monetary domain")
        assets.append(
            {
                "id": ident,
                "issuer": _text(x["issuer"], "issuer"),
                "lot_units": lot_units,
                "lot_mark": lot_mark,
                "opening": _int(x["opening_lots"], 0, MAX_MINOR, "opening lots"),
                "adv": _int(x["adv_minor"], 1, MAX_MINOR, "declared ADV minor proxy"),
                "sigma": _fraction(x["sigma_fraction"], 0, 10, "period volatility"),
                "fixed_fee": _int(
                    x["fixed_order_fee_minor"], 0, MAX_MINOR, "fixed active order fee"
                ),
                "per_lot_fee": _int(
                    x["fee_minor_per_lot"], 0, MAX_MINOR, "per-lot fee"
                ),
                "half_spread_bp": _fraction(
                    x["half_spread_bp"], 0, 10_000, "half spread bp"
                ),
                "kappa": _fraction(x["impact_kappa"], 0, 10, "impact coefficient"),
            }
        )
    axis = [x["id"] for x in assets] + ["CASH"]
    nav = cash + sum(a["lot_mark"] * a["opening"] for a in assets)
    if not 1 <= nav <= MAX_MINOR:
        raise ValueError("positive bounded pretrade marked NAV required")
    benchmark = spec["benchmark"]
    _fields(benchmark, {"axis", "weights", "effective_time", "available_time"})
    if (
        benchmark["axis"] != axis
        or _ts(benchmark["effective_time"]) > decision
        or _ts(benchmark["available_time"]) > decision
    ):
        raise ValueError("complete same-axis already-known benchmark required")
    if type(benchmark["weights"]) is not list or len(benchmark["weights"]) != len(axis):
        raise ValueError("explicit benchmark weight including cash required")
    bw = [_fraction(x, 0, 1, "benchmark weight") for x in benchmark["weights"]]
    if sum(bw) != 1:
        raise ValueError(
            "benchmark weights must sum to exactly one; no renormalization"
        )
    history = spec["prior_returns"]
    _fields(history, {"axis", "return_basis", "observations"})
    if (
        history["axis"] != axis
        or history["return_basis"] != "common_base_simple_total_returns_with_cash"
    ):
        raise ValueError("matched common-base asset and cash return basis required")
    observations = history["observations"]
    if type(observations) is not list or not 2 <= len(observations) <= 512:
        raise ValueError("bounded common prior return support required")
    rows = []
    previous = None
    for x in observations:
        _fields(x, {"period_end", "available_time", "returns"})
        end, available = _ts(x["period_end"]), _ts(x["available_time"])
        if not end <= available < decision or previous is not None and end <= previous:
            raise ValueError(
                "complete ordered prior-only return observation availability required"
            )
        previous = end
        if type(x["returns"]) is not list or len(x["returns"]) != len(axis):
            raise ValueError("missing asset or cash return; cannot optimize")
        rows.append(
            [_fraction(v, -1, 10, "common-period return") for v in x["returns"]]
        )
    cov = _covariance(rows)
    m = spec["mandate"]
    _fields(
        m,
        {
            "effective_time",
            "available_time",
            "min_cash_weight",
            "max_security_weight",
            "max_issuer_weight",
            "max_active_name_weight",
            "max_period_tracking_volatility",
            "max_gross_turnover",
            "participation_fraction",
            "minimum_trade_lots",
        },
    )
    if _ts(m["effective_time"]) > decision or _ts(m["available_time"]) > decision:
        raise ValueError("dated mandate must be known and effective at decision")
    minimum_cash = _fraction(m["min_cash_weight"], 0, 1, "minimum cash weight")
    max_name = _fraction(m["max_security_weight"], 0, 1, "maximum security weight")
    max_issuer = _fraction(m["max_issuer_weight"], 0, 1, "maximum issuer weight")
    max_active = _fraction(
        m["max_active_name_weight"], 0, 1, "maximum active name weight"
    )
    max_te = _fraction(
        m["max_period_tracking_volatility"], 0, 10, "maximum period tracking volatility"
    )
    max_turnover = _fraction(m["max_gross_turnover"], 0, 2, "maximum gross turnover")
    participation = _fraction(
        m["participation_fraction"], 0, 1, "participation fraction"
    )
    min_trade = _int(m["minimum_trade_lots"], 1, 10**8, "minimum trade lots")
    raw = spec["cost_budget_bp_grid"]
    if type(raw) is not list or not 1 <= len(raw) <= 12:
        raise ValueError("bounded prespecified cost budget grid required")
    budgets = [_int(v, 0, 10_000, "cost budget bp of pretrade NAV") for v in raw]
    if any(a >= b for a, b in zip(budgets, budgets[1:])):
        raise ValueError("strictly increasing unique cost budgets required")
    caps = [nav * b // 10_000 for b in budgets]
    # Construct bounded feasible-by-participation/minimum-trade domains.
    # Bound BEFORE expanding ranges; no huge candidate memory or silently
    # restricting otherwise eligible lots when the enumeration is too large.
    limits = []
    choices = []
    product = 1
    for a in assets:
        cap = (participation * a["adv"]) // a["lot_mark"]
        lo = max(0, a["opening"] - cap)
        hi = min(nav // a["lot_mark"], a["opening"] + cap)
        limits.append(
            {
                "id": a["id"],
                "lot_units": a["lot_units"],
                "mark_minor_per_lot": a["lot_mark"],
                "opening_lots": a["opening"],
                "min_candidate_lots": lo,
                "max_candidate_lots": hi,
                "max_trade_lots_by_adv_proxy": cap,
            }
        )
        if hi - lo + 1 > MAX_CANDIDATES or product * (hi - lo + 1) > MAX_CANDIDATES:
            return {
                "schema": "financial-discrete-portfolio-report-v1",
                "status": "withheld_enumeration_bound",
                "data_scope": spec["data_scope"],
                "currency": currency,
                "pretrade_nav_minor": nav,
                "limit": MAX_CANDIDATES,
                "evaluated_candidates": 0,
                "reason": "candidate Cartesian product exceeds fixed conservative bound; no sampling or relaxed target",
            }
        rows_a = [
            (n, _cost(a, n))
            for n in range(lo, hi + 1)
            if n == a["opening"] or abs(n - a["opening"]) >= min_trade
        ]
        product *= len(rows_a)
        choices.append(rows_a)
    best = [None] * len(caps)
    keys = [None] * len(caps)
    admitted = 0
    rejected = Counter()
    evaluated = 0
    for combination in itertools.product(*choices):
        evaluated += 1
        lots = tuple(item[0] for item in combination)
        raw_cost = [item[1] for item in combination]
        gross, fee, spread, impact, cost = (
            sum(part[j] for part in raw_cost) for j in range(5)
        )
        if cost > caps[-1]:
            rejected["above_largest_cost_budget"] += 1
            continue
        if Fraction(gross, nav) > max_turnover:
            rejected["gross_turnover"] += 1
            continue
        marked = [n * a["lot_mark"] for n, a in zip(lots, assets, strict=True)]
        new_cash = (
            cash
            - sum(
                (n - a["opening"]) * a["lot_mark"]
                for n, a in zip(lots, assets, strict=True)
            )
            - cost
        )
        post_nav = nav - cost
        if post_nav <= 0 or new_cash < 0:
            rejected["cash_or_positive_nav"] += 1
            continue
        if sum(marked) + new_cash != post_nav or cost != fee + spread + impact:
            raise ArithmeticError(
                "exact post-cost holdings/cash NAV reconciliation failed"
            )
        weights = [Fraction(v, post_nav) for v in [*marked, new_cash]]
        active = [w - b for w, b in zip(weights, bw, strict=True)]
        if (
            weights[-1] < minimum_cash
            or max(weights[:-1]) > max_name
            or max(map(abs, active[:-1])) > max_active
        ):
            rejected["cash_security_or_active_bounds"] += 1
            continue
        by_issuer = defaultdict(Fraction)
        for a, w in zip(assets, weights[:-1], strict=True):
            by_issuer[a["issuer"]] += w
        if max(by_issuer.values()) > max_issuer:
            rejected["issuer_concentration"] += 1
            continue
        variance = _variance(active, cov)
        if variance > max_te**2:
            rejected["prior_tracking_volatility"] += 1
            continue
        admitted += 1
        distance = sum(map(abs, active)) / 2
        key = (variance, distance, cost, lots)  # deterministic predeclared priority
        for j, budget in enumerate(caps):
            if cost <= budget and (keys[j] is None or key < keys[j]):
                keys[j] = key
                best[j] = {
                    "final_lots": dict(zip(axis[:-1], lots, strict=True)),
                    "trade_lots": {
                        a["id"]: n - a["opening"]
                        for n, a in zip(lots, assets, strict=True)
                    },
                    "final_whole_units": {
                        a["id"]: n * a["lot_units"]
                        for n, a in zip(lots, assets, strict=True)
                    },
                    "trade_whole_units": {
                        a["id"]: (n - a["opening"]) * a["lot_units"]
                        for n, a in zip(lots, assets, strict=True)
                    },
                    "trade_cost_by_security_minor": {
                        a["id"]: dict(
                            zip(
                                ("gross", "fee", "spread", "impact", "total"),
                                part,
                                strict=True,
                            )
                        )
                        for a, part in zip(assets, raw_cost, strict=True)
                    },
                    "ending_free_cash_minor": new_cash,
                    "ending_marked_nav_minor": post_nav,
                    "gross_traded_notional_minor": gross,
                    "fee_minor": fee,
                    "spread_minor": spread,
                    "impact_minor": impact,
                    "total_cost_minor": cost,
                    "gross_turnover_fraction": float(Fraction(gross, nav)),
                    "post_cost_weights": dict(
                        zip(axis, map(float, weights), strict=True)
                    ),
                    "issuer_weights": {
                        k: float(v) for k, v in sorted(by_issuer.items())
                    },
                    "prior_sample_tracking_variance": _rational(variance),
                    "prior_sample_period_tracking_volatility": math.sqrt(
                        float(variance)
                    ),
                    "half_l1_benchmark_distance": float(distance),
                }
    if evaluated != product or admitted + sum(rejected.values()) != evaluated:
        raise ArithmeticError("enumeration counts do not reconcile")
    frontier = [
        {
            "cost_budget_bp_initial_nav": b,
            "cost_budget_minor_floor": c,
            "status": "conditional_exact_enumerated_optimum"
            if row is not None
            else "no_feasible_candidate_in_admitted_domain",
            "candidate": row,
        }
        for b, c, row in zip(budgets, caps, best, strict=True)
    ]
    return {
        "schema": "financial-discrete-portfolio-report-v1",
        "status": "completed_bounded_enumeration",
        "data_scope": spec["data_scope"],
        "private_source_declaration": source,
        "source_rights_status": "caller_declaration_not_certified",
        "currency": currency,
        "decision_time": spec["decision_time"],
        "pretrade_nav_minor": nav,
        "opening_cash_minor": cash,
        "benchmark_axis": axis,
        "benchmark_weights": [float(v) for v in bw],
        "prior_return_observations": len(rows),
        "prior_first_period_end": observations[0]["period_end"],
        "prior_last_period_end": observations[-1]["period_end"],
        "evaluated_candidates": evaluated,
        "candidate_domain": limits,
        "feasible_under_largest_budget": admitted,
        "first_rejection_counts": dict(sorted(rejected.items())),
        "enumeration_limit": MAX_CANDIDATES,
        "cost_budget_tradeoff_frontier": frontier,
        "interpretation": [
            "All assets share declared base-currency marks, budget, prior simple total return panel and explicit cash return; market/source/calendar completeness not independently certified.",
            "Positive whole-lot positions only; hypothetical instantaneous same-mark trading, no venue fill, settlement, borrow, leverage or tax permission.",
            "Exact cash and cost: fixed active fee plus per-lot fee, ceiling half spread, exact ceiling square-root impact on declared ADV and sigma. No live quotes or calibration.",
            "Turnover is gross traded marked notional / opening NAV. Post-cost weights sum exactly one with explicit cash residual; no negative cash or inferred fractional lots.",
            "Exact centered prior sample covariance on same prior observations; objective is minimum one-period tracking variance, then half-L1 target distance, then modeled cost, then fixed lexicographic lot order. No annualization, alpha or future tracking claim.",
            "For each prespecified cost budget, optimum only over bounded enumerated whole-lot candidate domain and stipulated constraints; repeated frontier rows may occur. Not a full scalable Pareto solver or recommendation.",
            "Excess search complexity withholds candidate rather than truncate or silently relax. Negative or missing real marks rejected; actual availability and stake agreement remain external.",
        ],
    }
