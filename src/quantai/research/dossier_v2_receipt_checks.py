"""V2 local dossier admission for native forecast and fixed-basket receipts.

Limited aggregate identities are rechecked. Original predictions, labels, market
marks and scenario fixtures are not read or authenticated.
"""
from __future__ import annotations

import math
import re
from fractions import Fraction

from quantai.multicurrency.model import (
    MAX_CURRENCIES,
    MAX_POSITIONS,
    MAX_RATIO,
    MAX_SCENARIOS,
    age,
    clock,
    code,
    symbol,
)
from quantai.multicurrency.replay import SCOPE as VAL_SCOPE
from quantai.research.external_forecast_validation import (
    BIN_EDGES,
    BOOTSTRAP_DRAWS,
    BOOTSTRAP_SEED,
    EPSILON,
    MAX_BLOCK_LENGTH,
    MAX_HORIZON_MINUTES,
    MIN_ISSUE_CLUSTERS,
    parse_utc,
)
from quantai.research.external_forecast_validation import MAX_BYTES as FC_MAX_BYTES
from quantai.research.external_forecast_validation import MAX_ROWS as FC_MAX_ROWS
from quantai.research.external_forecast_validation import SCHEMA as FORECAST_SCHEMA
from quantai.research.local_evidence_dossier import _fields, _hash, _integer, _verify_frame

VALUATION_SCHEMA = "quantai.multicurrency.receipt.v1"
FC_UNKNOWN = [
    "actual_issue_and_label_publication_clocks", "data_lineage_and_rights",
    "target_definition_and_label_accuracy", "training_holdout_and_selection",
    "missing_forecasts_and_label_selection_mechanism", "deployment_distribution",
]
COMPONENTS = (
    "local_price_base_minor", "cash_fx_base_minor", "opening_position_fx_base_minor",
    "pure_fx_base_minor", "price_fx_interaction_base_minor", "total_change_base_minor",
    "reconciliation_residual_base_minor",
)
NUM = re.compile(r"(?:0|-?[1-9][0-9]{0,2047})\Z")
DEN = re.compile(r"[1-9][0-9]{0,2047}\Z")
MAX_LOG = -math.log(EPSILON) + 1e-8


def _bool(value) -> bool:
    if type(value) is not bool:
        raise ValueError("explicit status boolean required")
    return value


def _float(value, low=-math.inf, high=math.inf):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("forecast metric outside finite domain")
    return float(value)


def _close(a, b) -> bool:
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _ratio(value, num: int, den: int) -> None:
    if den == 0:
        if value is not None:
            raise ValueError("unsupported coverage ratio must be null")
    elif not _close(_float(value, 0, 1), num / den):
        raise ValueError("coverage ratio mismatch")


def _support(value, n: int, *, eligible: bool) -> dict:
    keys = {"model", "baseline", "joint", "model_coverage", "baseline_coverage", "joint_coverage"}
    if eligible:
        keys |= {"model_only", "baseline_only", "both_abstain"}
    s = _fields(value, keys)
    m, b, j = (_integer(s[k], 0, n) for k in ("model", "baseline", "joint"))
    if not max(0, m + b - n) <= j <= min(m, b):
        raise ValueError("joint support is infeasible")
    for k, count in (("model", m), ("baseline", b), ("joint", j)):
        _ratio(s[k + "_coverage"], count, n)
    if eligible:
        for k, count in (("model_only", m-j), ("baseline_only", b-j), ("both_abstain", n-m-b+j)):
            if _integer(s[k], 0, n) != count:
                raise ValueError("eligible support partition mismatch")
    return s


def _score(value, n: int, positives: int) -> dict:
    s = _fields(value, {"paired_count", "brier", "clipped_log_loss", "clipped_probability_count",
                        "calibration_bins", "calibration_ece_fixed_bins"})
    if _integer(s["paired_count"], 0, FC_MAX_ROWS) != n:
        raise ValueError("forecast score count mismatch")
    _integer(s["clipped_probability_count"], 0, n)
    bins = s["calibration_bins"]
    if type(bins) is not list or len(bins) != 10:
        raise ValueError("fixed calibration bin count")
    total = labels = 0
    gaps = []
    for k, entry in enumerate(bins):
        r = _fields(entry, {"lower", "upper", "upper_inclusive", "count", "mean_probability",
                            "observed_frequency", "small_sample"})
        c = _integer(r["count"], 0, n)
        if (_float(r["lower"], 0, 1) != BIN_EDGES[k] or _float(r["upper"], 0, 1) != BIN_EDGES[k+1]
                or _bool(r["upper_inclusive"]) != (k == 9) or _bool(r["small_sample"]) != (c < 20)):
            raise ValueError("calibration bin metadata mismatch")
        if c == 0:
            if r["mean_probability"] is not None or r["observed_frequency"] is not None:
                raise ValueError("empty calibration bin must have null means")
        else:
            pred = _float(r["mean_probability"], 0, 1)
            rate = _float(r["observed_frequency"], 0, 1)
            if pred < BIN_EDGES[k]-1e-12 or pred > BIN_EDGES[k+1]+1e-12:
                raise ValueError("calibration bin mean outside bin")
            count_positive = round(rate*c)
            if not _close(count_positive, rate*c):
                raise ValueError("calibration event count not integral")
            labels += count_positive
            gaps.append(c*abs(pred-rate))
        total += c
    if total != n or labels != positives:
        raise ValueError("calibration support or label count mismatch")
    if not n:
        if any(s[key] is not None for key in ("brier", "clipped_log_loss", "calibration_ece_fixed_bins")):
            raise ValueError("unsupported scores must be null")
    else:
        _float(s["brier"], 0, 1)
        _float(s["clipped_log_loss"], 0, MAX_LOG)
        if not _close(_float(s["calibration_ece_fixed_bins"], 0, 1), math.fsum(gaps)/n):
            raise ValueError("calibration ECE summary mismatch")
    return s


def verify_forecast(raw: bytes) -> dict:
    body, internal = _verify_frame(raw, "content_sha256", {
        "schema", "scope", "input", "declarations", "coverage", "model", "baseline",
        "paired", "uncertainty", "provenance", "limitations",
    })
    if body["schema"] != FORECAST_SCHEMA or body["scope"] != "descriptive_only":
        raise ValueError("not a native descriptive forecast receipt")
    inp = _fields(body["input"], {"sha256", "bytes"})
    _hash(inp["sha256"])
    _integer(inp["bytes"], 1, FC_MAX_BYTES)
    d = _fields(body["declarations"], {
        "horizon_minutes", "as_of_utc", "block_length_issue_clusters", "probability_units",
    })
    _integer(d["horizon_minutes"], 1, MAX_HORIZON_MINUTES)
    block = _integer(d["block_length_issue_clusters"], 1, MAX_BLOCK_LENGTH)
    cutoff = parse_utc(d["as_of_utc"])
    if d["probability_units"] != "binary_event_probability":
        raise ValueError("forecast probability units mismatch")
    c = _fields(body["coverage"], {
        "issued_rows", "instrument_count", "issue_cluster_count", "first_issue_utc", "last_issue_utc",
        "matured_targets", "future_targets", "label_observed_by_cutoff", "label_available_after_cutoff",
        "missing_label_and_availability", "matured_target_no_eligible_label", "all_issued_support",
        "eligible_label_support",
    })
    n = _integer(c["issued_rows"], 1, FC_MAX_ROWS)
    _integer(c["instrument_count"], 1, n)
    clusters = _integer(c["issue_cluster_count"], 1, n)
    first, last = parse_utc(c["first_issue_utc"]), parse_utc(c["last_issue_utc"])
    if not first <= last <= cutoff or (first == last) != (clusters == 1):
        raise ValueError("forecast issue clock coverage mismatch")
    mature = _integer(c["matured_targets"], 0, n)
    eligible = _integer(c["label_observed_by_cutoff"], 0, mature)
    if (_integer(c["future_targets"], 0, n) != n-mature
            or _integer(c["matured_target_no_eligible_label"], 0, n) != mature-eligible
            or eligible+_integer(c["label_available_after_cutoff"], 0, n)
            +_integer(c["missing_label_and_availability"], 0, n) != n):
        raise ValueError("forecast maturity/label partition mismatch")
    all_support = _support(c["all_issued_support"], n, eligible=False)
    label_support = _support(c["eligible_label_support"], eligible, eligible=True)
    for key in ("model", "baseline", "joint"):
        if not 0 <= all_support[key]-label_support[key] <= n-eligible:
            raise ValueError("eligible and all-issued support mismatch")
    paired = _fields(body["paired"], {"count", "positive_labels", "brier_gap_model_minus_baseline",
                                    "brier_skill_over_baseline", "brier_skill_status",
                                    "clipped_log_gap_model_minus_baseline"})
    k = _integer(paired["count"], 0, eligible)
    if k != label_support["joint"]:
        raise ValueError("paired count differs from common support")
    positives = _integer(paired["positive_labels"], 0, k)
    m, b = _score(body["model"], k, positives), _score(body["baseline"], k, positives)
    skill_status = paired["brier_skill_status"]
    if not k:
        if (skill_status != "withheld_no_paired_support" or any(paired[name] is not None for name in (
                "brier_gap_model_minus_baseline", "clipped_log_gap_model_minus_baseline", "brier_skill_over_baseline"))):
            raise ValueError("unsupported paired comparisons must be null")
    else:
        if (not _close(_float(paired["brier_gap_model_minus_baseline"], -1, 1), m["brier"]-b["brier"])
                or not _close(_float(paired["clipped_log_gap_model_minus_baseline"], -MAX_LOG, MAX_LOG),
                              m["clipped_log_loss"]-b["clipped_log_loss"])):
            raise ValueError("paired score gap mismatch")
        expected = None if b["brier"] <= 0 else 1-m["brier"]/b["brier"]
        if expected is None:
            status = "withheld_zero_or_rounded_zero_baseline"
        elif not math.isfinite(expected):
            status = "withheld_nonfinite_ratio"
        else:
            status = "defined"
        if skill_status != status:
            raise ValueError("Brier skill status mismatch")
        if status == "defined":
            if not _close(_float(paired["brier_skill_over_baseline"]), expected):
                raise ValueError("Brier skill summary mismatch")
        elif paired["brier_skill_over_baseline"] is not None:
            raise ValueError("undefined Brier skill must be null")
    u = _fields(body["uncertainty"], {
        "method", "seed", "planned_draws", "block_length_issue_clusters", "issue_clusters",
        "paired_issue_clusters", "retains_zero_paired_issue_clusters", "valid_draws", "status",
        "brier_gap_interval", "clipped_log_gap_interval",
    })
    pc = _integer(u["paired_issue_clusters"], 0, min(clusters, k))
    if (pc == 0) != (k == 0):
        raise ValueError("paired issue support mismatch")
    draws = _integer(u["valid_draws"], 0, BOOTSTRAP_DRAWS)
    if (u["method"] != "noncircular_moving_contiguous_issue_cluster_percentile"
            or _integer(u["seed"]) != BOOTSTRAP_SEED or _integer(u["planned_draws"]) != BOOTSTRAP_DRAWS
            or _integer(u["block_length_issue_clusters"]) != block or _integer(u["issue_clusters"]) != clusters
            or not _bool(u["retains_zero_paired_issue_clusters"])):
        raise ValueError("bootstrap declaration mismatch")
    small = clusters < max(MIN_ISSUE_CLUSTERS, 4*block) or pc < MIN_ISSUE_CLUSTERS
    expected_status = "withheld_small_sample" if small else (
        "withheld_insufficient_valid_draws" if draws < 0.95*BOOTSTRAP_DRAWS else "descriptive_percentile_only"
    )
    if u["status"] != expected_status or (small and draws != 0):
        raise ValueError("bootstrap status mismatch")
    for key, bound in (("brier_gap_interval", 1), ("clipped_log_gap_interval", MAX_LOG)):
        interval = u[key]
        if expected_status != "descriptive_percentile_only":
            if interval is not None:
                raise ValueError("withheld interval must be null")
        elif (type(interval) is not list or len(interval) != 2
              or _float(interval[0], -bound-1e-10, bound+1e-10) > _float(interval[1], -bound-1e-10, bound+1e-10)):
            raise ValueError("descriptive interval bounds mismatch")
    if body["provenance"] != {
        "timing_and_labels": "externally_asserted_not_independently_verified", "unknown": FC_UNKNOWN,
    }:
        raise ValueError("forecast provenance must stay explicitly unknown")
    if body["limitations"] != {
        "numeric_semantics": "Binary64 arithmetic; tiny positive squared losses can round to zero. Nonfinite skill withheld.",
        "clipped_log_epsilon": EPSILON,
        "clipped_log_semantics": "Diagnostic on clipped probabilities; not full strict log score for original probabilities.",
        "abstention": "Scores only paired available forecasts and labels; omitted support may change ranking.",
        "calibration": "Fixed probability bins, descriptive ECE; small bins are not evidence of calibration.",
        "timing": "Logical clocks checked; input alone cannot establish real as-issued availability or prevent training leakage.",
        "bootstrap": "Contiguous supplied issue groups, not equal elapsed time; row-weighted percentile sensitivity, no coverage guarantee.",
        "prespecification": "Horizon, cutoff and block length declared by caller; prior registration is not established.",
        "decision": "No research certification, deployment guarantee, financial advice or trading instruction.",
    }:
        raise ValueError("forecast limitations mismatch")
    return {"internal_sha256": internal, "evidence_class": "descriptive_forecast_receipt",
            "reported_unit": "issued_forecast_rows", "reported_units": n,
            "joint_support_count": k, "source_recomputed": False}


def _fraction(value, *, nullable: bool = False, nonnegative: bool = False) -> Fraction | None:
    if value is None and nullable:
        return None
    r = _fields(value, {"numerator", "denominator"})
    p, q = r["numerator"], r["denominator"]
    if type(p) is not str or type(q) is not str or not NUM.fullmatch(p) or not DEN.fullmatch(q):
        raise ValueError("noncanonical rational string")
    out = Fraction(int(p), int(q))
    if (str(out.numerator) != p or str(out.denominator) != q
            or (nonnegative and out < 0)):
        raise ValueError("rational not reduced or domain mismatch")
    return out


def _exact(value, expected) -> None:
    if _fraction(value, nullable=True) != expected:
        raise ValueError("valuation rational summary identity mismatch")


def _fx(value, source, target, anchor, at, active):
    f = _fields(value, {"route", "major_rate", "alternate_fixed_anchor_major_rate",
                        "direct_minus_anchor_major_rate", "edges"})
    main = _fraction(f["major_rate"], nullable=True, nonnegative=True)
    alt = _fraction(f["alternate_fixed_anchor_major_rate"], nullable=True, nonnegative=True)
    if main == 0 or alt == 0 or type(f["edges"]) is not list:
        raise ValueError("invalid FX rate or edge list")
    r = f["route"]
    if not active:
        if r != "inactive-no-conversion-required" or main is not None or alt is not None or f["edges"]:
            raise ValueError("inactive FX route mismatch")
    elif source == target:
        if r != "identity" or main != 1 or alt is not None or f["edges"]:
            raise ValueError("identity FX route mismatch")
    elif r == "missing-or-stale":
        if main is not None or alt is not None or f["edges"]:
            raise ValueError("missing FX route mismatch")
    else:
        expected = [(source, target)] if r == "direct" else (
            [(source, anchor), (anchor, target)] if r == "fixed-anchor" and anchor not in (source, target) else []
        )
        if not expected or len(f["edges"]) != len(expected) or main is None:
            raise ValueError("fixed route edge count mismatch")
        product = Fraction(1)
        for edge, (left, right) in zip(f["edges"], expected, strict=True):
            e = _fields(edge, {"from_currency", "to_currency", "source_direction", "major_rate",
                               "event_at", "observed_at", "age_seconds"})
            rate = _fraction(e["major_rate"], nonnegative=True)
            if ((e["from_currency"], e["to_currency"]) != (left, right)
                    or e["source_direction"] not in ("as-published", "reciprocal") or rate <= 0
                    or not clock(e["event_at"]) <= clock(e["observed_at"]) <= clock(at)
                    or _integer(e["age_seconds"], 0, 31*86400) != age(at, e["event_at"])
                    or max(rate.numerator, rate.denominator) > MAX_RATIO):
                raise ValueError("FX edge clock, orientation or rate mismatch")
            product *= rate
        if product != main or (alt is not None and (r != "direct" or anchor in (source, target))):
            raise ValueError("FX route product/alternate mismatch")
    _exact(f["direct_minus_anchor_major_rate"], None if main is None or alt is None else main-alt)
    return main


def _snapshot(value, base, anchor):
    s = _fields(value, {"at", "base_currency", "nav_complete", "nav_base_minor",
                        "missing_mark_count", "missing_fx_currency_count", "currencies"})
    at = s["at"]
    clock(at)
    if s["base_currency"] != base or type(s["currencies"]) is not list or not 2 <= len(s["currencies"]) <= MAX_CURRENCIES:
        raise ValueError("valuation snapshot currency metadata mismatch")
    rows = {}
    for row in s["currencies"]:
        q = _fields(row, {"currency", "minor_digits", "active", "cash_minor", "position_count",
                          "missing_mark_count", "position_minor", "local_total_minor", "oldest_mark_age_seconds",
                          "fx", "base_minor_per_local_minor", "nav_base_minor"})
        ccy = code(q["currency"])
        if ccy in rows:
            raise ValueError("duplicate valuation currency")
        rows[ccy] = q
    if list(rows) != sorted(rows) or base not in rows or anchor not in rows:
        raise ValueError("valuation currencies must be sorted and include base/anchor")
    digits = _integer(rows[base]["minor_digits"], 0, 4)
    results = {}
    for ccy, q in rows.items():
        d = _integer(q["minor_digits"], 0, 4)
        cash = _fraction(q["cash_minor"], nonnegative=True)
        count = _integer(q["position_count"], 0, MAX_POSITIONS)
        missing = _integer(q["missing_mark_count"], 0, count)
        pos = _fraction(q["position_minor"], nullable=True, nonnegative=True)
        if cash.denominator != 1 or (pos is not None and pos.denominator != 1) or (pos is None) != (missing > 0):
            raise ValueError("local minor unit or missing mark mismatch")
        if count == 0 and pos != 0:
            raise ValueError("zero-position subtotal mismatch")
        if count == missing:
            if q["oldest_mark_age_seconds"] is not None:
                raise ValueError("missing mark age must be null")
        else:
            _integer(q["oldest_mark_age_seconds"], 0, 31*86400)
        active = cash > 0 or count > 0
        if _bool(q["active"]) != active:
            raise ValueError("active currency flag mismatch")
        rate = _fx(q["fx"], ccy, base, anchor, at, active)
        factor = None if rate is None else rate*Fraction(10**digits, 10**d)
        total = None if pos is None else cash+pos
        nav = Fraction(0) if not active else (None if factor is None or total is None else total*factor)
        _exact(q["base_minor_per_local_minor"], factor)
        _exact(q["local_total_minor"], total)
        _exact(q["nav_base_minor"], nav)
        results[ccy] = (d, cash, count, missing, pos, factor, nav, active, q["fx"]["route"])
    if sum(v[2] for v in results.values()) > MAX_POSITIONS:
        raise ValueError("position count exceeds fixture bound")
    total_nav = _complete_sum(v[6] for v in results.values())
    if (_bool(s["nav_complete"]) != (total_nav is not None)
            or _integer(s["missing_mark_count"]) != sum(v[3] for v in results.values())
            or _integer(s["missing_fx_currency_count"]) != sum(v[7] and v[5] is None for v in results.values())):
        raise ValueError("snapshot completeness mismatch")
    _exact(s["nav_base_minor"], total_nav)
    return at, results, total_nav


def _complete_sum(values):
    v = tuple(values)
    return None if any(x is None for x in v) else sum(v, Fraction(0))


def _effects(a, b):
    if a[:3] != b[:3]:
        raise ValueError("valuation fixed holdings summary mismatch")
    if not a[7] and not b[7]:
        return (Fraction(0),)*7
    if any(v is None for v in (a[4], b[4], a[5], b[5])):
        return (None,)*7
    dp, dr = b[4]-a[4], b[5]-a[5]
    lp, cf, pf, inter = dp*a[5], a[1]*dr, a[4]*dr, dp*dr
    fx, total = cf+pf, b[6]-a[6]
    return lp, cf, pf, fx, inter, total, total-lp-fx-inter


def verify_valuation(raw: bytes) -> dict:
    body, internal = _verify_frame(raw, "receipt_sha256", {"schema", "mode", "scope", "fixture_sha256",
                                                         "base_currency", "anchor_currency", "opening", "closing",
                                                         "attribution", "scenarios"})
    if body["schema"] != VALUATION_SCHEMA or body["mode"] != "offline-valuation" or body["scope"] != VAL_SCOPE:
        raise ValueError("not a native offline valuation receipt")
    _hash(body["fixture_sha256"])
    base, anchor = code(body["base_currency"]), code(body["anchor_currency"])
    if base == anchor:
        raise ValueError("base and anchor must differ")
    a_at, a, a_nav = _snapshot(body["opening"], base, anchor)
    b_at, b, b_nav = _snapshot(body["closing"], base, anchor)
    if clock(a_at) >= clock(b_at) or list(a) != list(b):
        raise ValueError("snapshot chronology or currency domain mismatch")
    attr = _fields(body["attribution"], {"complete", "currencies", *COMPONENTS})
    if type(attr["currencies"]) is not list or len(attr["currencies"]) != len(a):
        raise ValueError("attribution currency count mismatch")
    components = []
    for ccy, row in zip(a, attr["currencies"], strict=True):
        r = _fields(row, {"currency", "complete", "fx_route_label_changed", *COMPONENTS})
        effects = _effects(a[ccy], b[ccy])
        if (r["currency"] != ccy or _bool(r["complete"]) != all(v is not None for v in effects)
                or _bool(r["fx_route_label_changed"]) != (a[ccy][8] != b[ccy][8])
                or effects[-1] not in (None, 0)):
            raise ValueError("attribution fixed-basket metadata or residual mismatch")
        for key, expected in zip(COMPONENTS, effects, strict=True):
            _exact(r[key], expected)
        components.append(effects)
    totals = tuple(_complete_sum(row[i] for row in components) for i in range(7))
    if _bool(attr["complete"]) != (totals[-2] is not None):
        raise ValueError("attribution completeness mismatch")
    if totals[-2] != (None if a_nav is None or b_nav is None else b_nav-a_nav):
        raise ValueError("attribution NAV difference mismatch")
    for key, expected in zip(COMPONENTS, totals, strict=True):
        _exact(attr[key], expected)
    scenarios = body["scenarios"]
    if type(scenarios) is not list or len(scenarios) > MAX_SCENARIOS:
        raise ValueError("scenario count bound")
    names = set()
    for scenario in scenarios:
        q = _fields(scenario, {"name", "complete", "stressed_nav_base_minor", "change_base_minor", "currencies"})
        name = symbol(q["name"])
        if name in names or type(q["currencies"]) is not list or len(q["currencies"]) != len(b):
            raise ValueError("scenario names or currency rows mismatch")
        names.add(name)
        values = []
        for ccy, row in zip(b, q["currencies"], strict=True):
            r = _fields(row, {"currency", "local_price_multiplier", "fx_multiplier",
                             "stressed_nav_base_minor", "change_base_minor"})
            lp, fx = _fraction(r["local_price_multiplier"], nonnegative=True), _fraction(r["fx_multiplier"], nonnegative=True)
            if (r["currency"] != ccy or not 0 < lp <= MAX_RATIO or not 0 < fx <= MAX_RATIO
                    or max(lp.numerator, lp.denominator, fx.numerator, fx.denominator) > MAX_RATIO
                    or (ccy == base and fx != 1)):
                raise ValueError("scenario multiplier or currency mismatch")
            close = b[ccy]
            stressed = Fraction(0) if not close[7] else (
                None if close[4] is None or close[5] is None else (close[1]+close[4]*lp)*close[5]*fx
            )
            delta = None if stressed is None or close[6] is None else stressed-close[6]
            _exact(r["stressed_nav_base_minor"], stressed)
            _exact(r["change_base_minor"], delta)
            values.append(stressed)
        total = _complete_sum(values)
        if _bool(q["complete"]) != (total is not None):
            raise ValueError("scenario completeness mismatch")
        _exact(q["stressed_nav_base_minor"], total)
        _exact(q["change_base_minor"], None if total is None or b_nav is None else total-b_nav)
    return {"internal_sha256": internal, "evidence_class": "declared_fixed_basket_valuation_receipt",
            "reported_unit": "valuation_snapshots", "reported_units": 2,
            "currency_count": len(a), "scenario_count": len(scenarios), "source_recomputed": False}
