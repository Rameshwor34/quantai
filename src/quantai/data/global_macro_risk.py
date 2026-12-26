"""Fixed, retrospective three-source macro/FX/commodity risk description.

No forecast, strategy selection, trade, or redistribution. All arithmetic uses
rational source values and integer quantisation for reproducible aggregates.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from datetime import date
from fractions import Fraction
from pathlib import Path

from quantai.data import bis_policy_rate as bis
from quantai.data import ecb_reference_fx as ecb
from quantai.data import worldbank_commodity as wb
from quantai.data.macro_fx_alignment import load_sources
from quantai.paper.journal import _checked_local_path

ASSETS = ("EUR", "JPY", "GBP", "oil_average", "copper", "gold")
FX = ASSETS[:3]
COMMODITIES = ASSETS[3:]
AREAS = ("US", "XM", "JP", "GB")
LAGS = (2, 3, 4)
WINDOWS = ((2000, 2007), (2008, 2015), (2016, 2024))
REGIMES = ("all_nonfalling_some_rising", "all_nonrising_some_falling", "mixed", "all_unchanged")
MIN_CELL = 12
SCALE = 100_000_000  # ticks per percent
TAIL = -5 * SCALE


def shift(m: date, offset: int) -> date:
    if m.day != 1 or type(offset) is not int:
        raise ValueError("calendar month required")
    year, month = divmod(m.year * 12 + m.month - 1 + offset, 12)
    return date(year, month + 1, 1)


def months(a: int, b: int) -> tuple[date, ...]:
    return tuple(date(y, m, 1) for y in range(a, b+1) for m in range(1, 13))


def fx_means(rows: tuple[ecb.ReferenceRow, ...]) -> dict[date, dict[str, Fraction]]:
    """Monthly average of same-date USD/foreign-currency reference rates.

    A month is rejected as a whole if any selected quote is missing on any
    reported date, fewer than 15 dates are present, or either boundary is
    more than four calendar days away. No business-day calendar assertion.
    """
    grouped: dict[date, list] = {}
    prev = date.min
    for row in rows:
        if row.day <= prev:
            raise ValueError("unordered or duplicate FX dates")
        prev = row.day
        quotes = {k: ecb.cross_rate(row, k, "USD") for k in FX}
        if any(v is not None and v <= 0 for v in quotes.values()):
            raise ValueError("nonpositive FX quote")
        grouped.setdefault(row.day.replace(day=1), []).append((row.day, quotes))
    out = {}
    for m, group in grouped.items():
        if (len(group) < 15 or (group[0][0] - m).days > 4
                or (shift(m, 1) - group[-1][0]).days > 5
                or any(v is None for _, quotes in group for v in quotes.values())):
            continue
        out[m] = {k: sum((q[k] for _, q in group), Fraction()) / len(group) for k in FX}
    return out


def regime(rates: dict[str, dict[date, int]], target: date, lag: int) -> str | None:
    if lag not in LAGS:
        raise ValueError("unregistered lag")
    end = shift(target, -lag)
    start = shift(end, -1)
    changes = []
    for area in AREAS:
        a, b = rates[area].get(start), rates[area].get(end)
        if a is None or b is None:
            return None
        if type(a) is not int or type(b) is not int:
            raise ValueError("invalid rate tick")
        changes.append(b - a)
    if all(v == 0 for v in changes):
        return REGIMES[3]
    if all(v >= 0 for v in changes):
        return REGIMES[0]
    if all(v <= 0 for v in changes):
        return REGIMES[1]
    return REGIMES[2]


def change_ticks(a: Fraction, b: Fraction) -> int:
    if not isinstance(a, Fraction) or not isinstance(b, Fraction) or a <= 0 or b <= 0:
        raise ValueError("positive rational levels required")
    return round(100 * SCALE * (b / a - 1))


def _avg_ticks(values: list[int]) -> int:
    return round(Fraction(sum(values), len(values)))


def _metrics(rows: list[tuple[date, dict[str, int]]]) -> dict:
    n = len(rows)
    years = sorted({m.year for m, _ in rows})
    if n < MIN_CELL:
        return {"months": n, "calendar_years": len(years), "suppressed": True}
    asset_stats = {}
    for k in ASSETS:
        vals = [r[k] for _, r in rows]
        loo = []
        for year in years:
            subset = [abs(r[k]) for m, r in rows if m.year != year]
            if len(subset) >= MIN_CELL:
                loo.append(_avg_ticks(subset))
        asset_stats[k] = {
            "negative_months": sum(v < 0 for v in vals),
            "at_or_below_minus_five_percent_months": sum(v <= TAIL for v in vals),
            "mean_absolute_change_ticks": _avg_ticks([abs(v) for v in vals]),
            "leave_one_calendar_year_out_mean_absolute_change_ticks_range":
                [min(loo), max(loo)] if len(loo) == len(years) and len(years) >= 2 else None,
        }
    pair_counts = {}
    for a, b in itertools.combinations(ASSETS, 2):
        pair_counts[f"{a}|{b}"] = {
            "both_negative": sum(r[a] < 0 and r[b] < 0 for _, r in rows),
            "both_at_or_below_minus_five_percent": sum(r[a] <= TAIL and r[b] <= TAIL for _, r in rows),
        }
    return {"months": n, "calendar_years": len(years), "suppressed": False,
            "assets": asset_stats, "pairs": pair_counts}


def study(fx: dict, commodities: dict, rates: dict) -> dict:
    if set(rates) != set(AREAS):
        raise ValueError("unexpected policy area cohort")
    results = {}
    for a, b in WINDOWS:
        rows = []
        outcome_rows = []
        missing_areas = dict.fromkeys(AREAS, 0)
        counts = {"scheduled_months": len(months(a, b)), "missing_fx_endpoint": 0,
                  "missing_commodity_endpoint": 0, "missing_any_lag_regime": 0,
                  "joint_supported": 0}
        for m in months(a, b):
            p = shift(m, -1)
            # No substitute month or missing currency/commodity.
            f = fx.get(p), fx.get(m)
            c = commodities.get(p), commodities.get(m)
            f_bad = any(x is None or any(x.get(k) is None for k in FX) for x in f)
            c_bad = any(x is None or any(x.get(k) is None for k in COMMODITIES) for x in c)
            regimes = {lag: regime(rates, m, lag) for lag in LAGS}
            r_bad = any(v is None for v in regimes.values())
            counts["missing_fx_endpoint"] += f_bad
            counts["missing_commodity_endpoint"] += c_bad
            counts["missing_any_lag_regime"] += r_bad
            for area in AREAS:
                missing_areas[area] += any(shift(m, -lag - offset) not in rates[area] for lag in LAGS for offset in (0, 1))
            if f_bad or c_bad:
                continue
            moves = {k: change_ticks(f[0][k], f[1][k]) for k in FX}
            moves.update({k: change_ticks(Fraction(c[0][k]), Fraction(c[1][k])) for k in COMMODITIES})
            outcome_rows.append((m, moves))
            if r_bad:
                continue
            counts["joint_supported"] += 1
            rows.append((m, moves, regimes))
        # Identical target rows across all asset/pair summaries AND all lag choices.
        lag_results = {}
        for lag in LAGS:
            lag_results[str(lag)] = {r: _metrics([(m, values) for m, values, labels in rows if labels[lag] == r])
                                     for r in REGIMES}
        results[f"{a}-{b}"] = {
            "coverage": counts,
            "policy_area_missing_any_lag_month_counts": missing_areas,
            "outcomes_only_before_policy_coverage_filter": _metrics(outcome_rows),
            "overall": _metrics([(m, values) for m, values, _ in rows]),
            "lagged_regimes": lag_results,
            "regime_agreement_counts": {f"{i}|{j}": sum(r[i] == r[j] for _, _, r in rows)
                                        for i, j in itertools.combinations(LAGS, 2)},
        }
    return results


def receipt_bytes(root: Path) -> bytes:
    root = Path(root)
    # Native parsers pin and validate exact data + receipt bytes; reject reparse
    # points on every local ancestor and source filename before parsing.
    files = (bis.ZIP, bis.RECEIPT, "eurofxref-hist.zip", "ecb-source-receipt.json",
             wb.FILENAME, wb.RECEIPT_FILENAME)
    for name in files:
        _checked_local_path(root / name, exists=True)
    policy, fx = load_sources(root)
    commodity = wb.load_pilot(root)
    rates = {area: policy.series["M", area].observations for area in AREAS}
    result = {
        "schema": "quantai-global-macro-risk-description-v1",
        "status": "retrospective_latest_capture_local_description_only",
        "sources": {
            "BIS": {"sha256": bis.ZIP_SHA256, "receipt_sha256": bis.RECEIPT_SHA256,
                    "capture_utc": bis.CAPTURE.isoformat(),
                    "metadata": bis.METADATA_URL, "terms": bis.TERMS_URL,
                    "rights": "conditional-review"},
            "ECB": {"sha256": fx.zip_digest, "receipt_sha256": fx.receipt_digest,
                    "capture_utc": fx.capture.isoformat(), "metadata": ecb.ECB_REFERENCE,
                    "terms": ecb.ECB_TERMS, "rights": "conditional-review"},
            "World_Bank": {"sha256": wb.SOURCE_SHA256, "receipt_sha256": wb.RECEIPT_SHA256,
                           "capture_utc": wb.CAPTURE.isoformat(), "metadata": wb.CATALOG_URL,
                           "terms": wb.LICENSE_URL, "rights": "conditional-review"},
        },
        "protocol": {
            "windows_fixed_before_computation": [list(w) for w in WINDOWS],
            "policy_areas": list(AREAS),
            "asset_levels": dict(zip(ASSETS, ["monthly average USD/EUR reference",
                "monthly average USD/JPY reference", "monthly average USD/GBP reference",
                "WB oil average USD/barrel", "WB copper USD/metric tonne",
                "WB gold USD/troy ounce"], strict=True)),
            "regime": "sign consensus of same adjacent BIS end-of-period monthly policy-rate changes; no rate weighting",
            "lag_months": list(LAGS),
            "lag_limitation": "target month m uses m-lag versus m-lag-1; fixed historical offsets, NOT observed releases",
            "target": "adjacent monthly average level percent change, not an executed return or total return",
            "fx_min_reported_days": 15, "fx_boundary_calendar_gap_days": 4,
            "minimum_cell_count": MIN_CELL, "ticks_per_percent": SCALE,
            "tail_ticks": TAIL, "rounding": "nearest integer ties to even",
            "sensitivity": "leave one calendar year out; descriptive range, not CI",
            "common_cohort": "all six target series and all three lagged regimes; no imputation or lag selection",
        },
        "results": study(fx_means(fx.rows), commodity.rows, rates),
        "claims": {"historical_as_issued_verified": False, "actual_release_timing_verified": False,
                   "market_calendar_verified": False, "causal_effect_established": False,
                   "forecast_edge_established": False, "portfolio_risk_estimated": False,
                   "commercial_clearance": False, "valuation_certified": False,
                   "orders_authorized": False, "raw_rows_exported": False},
        "limitations": ["source revisions, instrument splices and methodology changes possible",
            "BIS Japan metadata says no policy rate April 2013 to September 2016; missing is not unchanged",
            "conditioned sample may differ materially from complete outcome-only monthly coverage",
            "USD reference direction shared; monthly averages are asynchronous across providers",
            "tail thresholds descriptive, not calibrated risk limits; multiple cells dependent",
            "regime is four-policy-area mixed panel, not a worldwide central-bank census",
            "no equity, crypto, bonds, spreads, costs, returns or investability inference",
            "gold source has a documented 2025 methodology break outside all study windows",
            "fixed retrospective design not time-stamped preregistration or held-out research"],
    }
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
