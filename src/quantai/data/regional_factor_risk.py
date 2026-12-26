"""Local same-label global regional factor risk and cross-market stress study."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from itertools import combinations
from pathlib import Path

from quantai.data import ecb_reference_fx as ecb
from quantai.data import global_factor_source as ff
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path

WINDOWS = ((2000, 2007), (2008, 2015), (2016, 2024))
REGIONS = ff.DAILY_REGIONS
MIN_N = 30
FX_SCALE = 100_000_000  # ticks per percent; exact rounded
CURVE_STRESS_BP = 10
FX_STRESS_TICKS = FX_SCALE
FACTOR_FIELDS = ("Mkt-RF", "SMB", "HML", "RMW", "CMA")
STRESS = ("neither", "curve_only", "fx_only", "both")
# Printed factor percentages have two decimals; double ticks allows exact 50:50
# illustrative arithmetic combinations without float rounding.
FACTOR_SCALE = 200


def pairs_previous(dates: set[date]) -> dict[date, date]:
    labels = sorted(dates)
    return dict(zip(labels[1:], labels[:-1], strict=True))


def region_values(rows: dict, day: date) -> dict[str, int] | None:
    found = {region: rows[region].get(day) for region in REGIONS}
    if any(v is None or any(v.get(k) is None for k in FACTOR_FIELDS) for v in found.values()):
        return None
    values = {}
    for r in REGIONS:
        for k in FACTOR_FIELDS:
            value = found[r][k] * FACTOR_SCALE
            if not value.is_finite() or value != value.to_integral_value() or value % 2:
                raise ValueError("invalid two-decimal percentage factor")
            values[f"{r}|{k}"] = int(value)
    values["eu_jp_equal_market_exposure"] = (
        values["europe|Mkt-RF"] + values["japan|Mkt-RF"]) // 2
    return values


def stress_flags(curve_bp: int, eur_ticks: int, jpy_ticks: int) -> str:
    if any(type(x) is not int for x in (curve_bp, eur_ticks, jpy_ticks)):
        raise ValueError("integer stress units required")
    c = abs(curve_bp) >= CURVE_STRESS_BP
    f = max(abs(eur_ticks), abs(jpy_ticks)) >= FX_STRESS_TICKS
    return STRESS[int(c) + 2 * int(f)]


def cross_market(old: date, day: date, fx: dict, nominal: dict) -> dict | None:
    # Exact predecessor of every input must already agree; not an as-of join.
    if not 1 <= (day - old).days <= 4:
        return None
    quotes = [fx.get(d) for d in (old, day)]
    rates = [nominal.get(d) for d in (old, day)]
    if any(x is None for x in (*quotes, *rates)):
        return None
    changes = {}
    for currency in ("EUR", "JPY"):
        a, b = (ecb.cross_rate(q, currency, "USD") for q in quotes)
        if a is None or b is None:
            return None
        if a <= 0 or b <= 0:
            raise ValueError("positive currency quote required")
        changes[currency] = round(100 * FX_SCALE * (b / a - 1))
    slopes = []
    for r in rates:
        a, b = r.get("10 Yr"), r.get("2 Yr")
        if a is None or b is None:
            return None
        bp = (a - b) * 100
        if not bp.is_finite() or bp != bp.to_integral_value():
            raise ValueError("noninteger Treasury bp")
        slopes.append(int(bp))
    curve = slopes[1] - slopes[0]
    return {"curve_bp": curve, "eur_ticks": changes["EUR"], "jpy_ticks": changes["JPY"],
            "state": stress_flags(curve, changes["EUR"], changes["JPY"])}


def _moment(values: list[int]) -> dict:
    n = len(values)
    s = sum(values)
    square = sum(v*v for v in values)
    # Exact rational population variance: n*sumsq-sum² over n².
    return {"mean_absolute_factor_ticks": round_ratio(sum(abs(v) for v in values), n),
            "negative_labels": sum(v < 0 for v in values),
            "at_or_below_minus_one_percent": sum(v <= -FACTOR_SCALE for v in values),
            "population_variance_factor_tick_squared": round_ratio(n*square-s*s, n*n)}


def round_ratio(num: int, den: int) -> int:
    from fractions import Fraction
    return round(Fraction(num, den))


def summarize(rows: list[tuple[date, dict[str, int]]]) -> dict:
    n = len(rows)
    years = sorted({m.year for m, _ in rows})
    if n < MIN_N:
        return {"labels": n, "calendar_years": len(years), "suppressed": True}
    names = sorted(rows[0][1])
    moments = {k: _moment([v[k] for _, v in rows]) for k in names}
    target = "eu_jp_equal_market_exposure"
    loo = []
    for y in years:
        subset = [abs(v[target]) for d, v in rows if d.year != y]
        if len(subset) >= MIN_N:
            loo.append(round_ratio(sum(subset), len(subset)))
    eu, jp = "europe|Mkt-RF", "japan|Mkt-RF"
    a, b = [v[eu] for _, v in rows], [v[jp] for _, v in rows]
    va = n*sum(x*x for x in a)-sum(a)**2
    vb = n*sum(x*x for x in b)-sum(b)**2
    cov = n*sum(x*y for x, y in zip(a, b, strict=True))-sum(a)*sum(b)
    mix = [v[target] for _, v in rows]
    var_mix = n*sum(x*x for x in mix)-sum(mix)**2
    if 4*var_mix != va+vb+2*cov:
        raise ValueError("factor variance identity failed")
    market = [f"{r}|Mkt-RF" for r in REGIONS]
    return {"labels": n, "calendar_years": len(years), "suppressed": False,
            "factor_moments": moments,
            "market_both_negative_counts": {f"{x}:{y}": sum(v[x] < 0 and v[y] < 0 for _, v in rows)
                                             for x, y in combinations(market, 2)},
            "eu_jp_rounded_population_covariance_tick_squared": round_ratio(cov, n*n),
            "equal_exposure_exact_variance_identity": True,
            "equal_exposure_loo_year_mean_absolute_ticks_range":
                [min(loo), max(loo)] if len(loo) == len(years) and len(years) >= 2 else None}


def study(rows: dict, fx: dict, nominal: dict, emerging_monthly: dict) -> dict:
    if set(rows) != set(REGIONS):
        raise ValueError("registered daily regions required")
    all_axes = [set(rows[r]) for r in REGIONS] + [set(fx), set(nominal)]
    pred = [pairs_previous(a) for a in all_axes]
    factor_axis = set.intersection(*all_axes[:3])
    result = {}
    for a, b in WINDOWS:
        factor_rows = []
        joint_rows = []
        missing = {"factor_fields_missing": 0, "external_label_missing": 0,
                   "predecessor_disagreement": 0, "external_endpoint_or_gap_failure": 0}
        labels = sorted(d for d in factor_axis if a <= d.year <= b)
        for day in labels:
            value = region_values(rows, day)
            if value is None:
                missing["factor_fields_missing"] += 1
                continue
            factor_rows.append((day, value))
            if day not in fx or day not in nominal:
                missing["external_label_missing"] += 1
                continue
            predecessors = {p.get(day) for p in pred}
            if len(predecessors) != 1 or None in predecessors:
                missing["predecessor_disagreement"] += 1
                continue
            external = cross_market(predecessors.pop(), day, fx, nominal)
            if external is None:
                missing["external_endpoint_or_gap_failure"] += 1
                continue
            joint_rows.append((day, value, external))
        common = [(d, v) for d, v, _ in joint_rows]
        if len(labels) != len(common) + sum(missing.values()):
            raise ValueError("cohort coverage did not reconcile")
        # All cells conditioned on a contemporaneous same-label stress flag.
        # Absolutely no causal timing or forward prediction claim.
        states = {st: summarize([(d, v) for d, v, ex in joint_rows if ex["state"] == st])
                  for st in STRESS}
        months = {d for d in emerging_monthly if a <= d.year <= b}
        if any(d.day != 1 for d in months):
            raise ValueError("invalid emerging monthly label")
        # This is deliberately a separate coverage count, no pooled moments,
        # no daily alignment, and no invented emerging daily series.
        result[f"{a}-{b}"] = {
            "daily_factor_intersection_labels": len(labels),
            "daily_region_label_counts": {r: sum(a <= d.year <= b for d in rows[r]) for r in REGIONS},
            "exclusive_missing_counts": missing,
            "all_regional_factor_complete": summarize(factor_rows),
            "external_joint_common": summarize(common),
            "contemporaneous_stress_cells": states,
            "emerging_monthly_expected_labels": 12*(b-a+1),
            "emerging_monthly_observed_labels": len(months),
            "emerging_monthly_complete_selected_fields": sum(
                all(emerging_monthly[d].get(k) is not None for k in FACTOR_FIELDS) for d in months),
        }
    return result


def receipt_bytes(root: Path) -> bytes:
    root = Path(root)
    filenames = [ff.RECEIPT_NAME, *(s.zip_name for s in ff.SPECS), "source_receipt.json",
                 *(s.filename for s in tsy.SOURCES), "eurofxref-hist.zip", "ecb-source-receipt.json"]
    for name in filenames:
        _checked_local_path(root / name, exists=True)
    factors = ff.load_sources(root)
    treasury = tsy.load_pinned_sources(root)
    fx = ecb.load_archive(root / "eurofxref-hist.zip", root / "ecb-source-receipt.json",
                          ecb.ARCHIVE_SHA, ecb.RECEIPT_SHA)
    result = {
        "schema": "quantai-regional-factor-risk-v1",
        "scope": "latest-capture same-label retrospective local factor/co-movement description",
        "sources": {
            "Fama_French": {"metadata": ff.CATALOG_URL, "rights": "research-only",
                           "receipt_sha256": ff.RECEIPT_SHA256,
                           "archives": {s.key: {"sha256": s.sha256, "capture_utc": s.capture} for s in ff.SPECS}},
            "Treasury": {"metadata": tsy.METHODOLOGY_URL, "rights": "conditional-review",
                         "receipt_sha256": tsy.RECEIPT_SHA256,
                         "archives": {s.key: {"sha256": s.sha256, "capture_utc": s.retrieved_utc} for s in tsy.SOURCES}},
            "ECB": {"metadata": ecb.ECB_REFERENCE, "terms": ecb.ECB_TERMS, "rights": "conditional-review",
                    "receipt_sha256": fx.receipt_digest, "archive_sha256": fx.zip_digest,
                    "capture_utc": fx.capture.isoformat()},
        },
        "protocol": {
            "fixed_windows": [list(w) for w in WINDOWS],
            "same_daily_factor_rows": list(REGIONS),
            "selected_fields": list(FACTOR_FIELDS),
            "factor_ticks_per_percent": FACTOR_SCALE, "fx_ticks_per_percent": FX_SCALE,
            "treasury_curve": "10-year minus 2-year nominal annual par-yield in bp; adjacent change not bond return",
            "fx": "USD per EUR and USD per JPY same predecessor label percent change, not executable quotes",
            "stress_threshold": "absolute curve change >=10bp and/or absolute either FX change >=1% (exact rounded ticks)",
            "same_predecessor_all_five_date_axes": True, "maximum_calendar_gap": 4,
            "minimum_cell_count": MIN_N, "population_variance": "integer rational numerator divided by n^2; rounded ties-even",
            "static_exposure": "arithmetic 50:50 Europe/Japan market excess factor values; no strategy or wealth calculation",
            "sensitivity": "leave-one-calendar-year-out mean absolute exposure change range, not CI",
            "emerging_monthly_separate_coverage_only": True,
        },
        "results": study({r: factors[r].daily for r in REGIONS}, {q.day: q for q in fx.rows},
                         treasury["nominal"].rows, factors["emerging"].monthly),
        "limitations": ["daily labels, calendars, and observation close clocks not independently verified",
            "shared developed constituents and risk-free definition; neither independent samples nor investable exposures",
            "same-day stress is contemporaneous not predictive; no rolling strategy, order, execution or portfolio NAV",
            "historical revisions and changing regional universe; fixed retrospective protocol not preregistration",
            "emerging monthly factors are NOT daily factors or compounding equivalents",
            "dependent sample cells, descriptive variation not confidence intervals"],
        "claims": {"as_issued_verified": False, "model_or_edge_verified": False, "causal_verified": False,
                   "actual_tradable_portfolio": False, "orders_authorized": False,
                   "commercial_clearance": False, "valuation_certified": False, "raw_rows_exported": False},
    }
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
