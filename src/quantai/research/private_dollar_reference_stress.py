"""Private noncommercial daily dollar-reference collateral sensitivity.

Retrospective archive observations only; no issuer classification, tradability,
first-availability assertion or commercial data/model export.
"""
from __future__ import annotations

import csv
import hashlib
import io
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import exact_fields, identifier, rational

SCHEMA = "quantai.private-dollar-reference-stress.v1"
LIMIT = 4 * 1024 * 1024
THRESHOLDS = (Fraction(1, 1000), Fraction(1, 100), Fraction(5, 100))


def day(value):
    if type(value) is not str:
        raise ValueError("date text required")
    candidate = date.fromisoformat(value)
    if candidate.isoformat() != value:
        raise ValueError("native YYYY-MM-DD label required")
    return candidate


def price(value):
    if value == "":
        return None
    if type(value) is not str or len(value) > 45:
        raise ValueError("bounded decimal reference required")
    try:
        d = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid price") from exc
    if not d.is_finite() or d <= 0 or d > Decimal("1e12") or d.as_tuple().exponent < -30:
        raise ValueError("invalid finite positive dollar reference")
    return Fraction(d)


def read_series(root, entry):
    exact_fields(entry, {"label", "filename", "file_sha256"})
    label = identifier(entry["label"])
    name = entry["filename"]
    if name != f"{label.lower()}.csv":
        raise ValueError("literal source filename must match declared label")
    raw = read_bounded(root / name, LIMIT)
    if hashlib.sha256(raw).hexdigest() != entry["file_sha256"]:
        raise ValueError("private source pin mismatch")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if (reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames)
            or not {"time", "PriceUSD"}.issubset(reader.fieldnames)):
        raise ValueError("required unique native headers absent")
    out = {}
    prior = None
    for i, row in enumerate(reader):
        if i >= 30000 or None in row or any(value is None for value in row.values()):
            raise ValueError("row width or count invalid")
        at = day(row["time"])
        if prior is not None and at <= prior:
            raise ValueError("source dates must be strictly increasing and unique")
        prior = at
        out[at] = price(row["PriceUSD"])
    if not out:
        raise ValueError("empty native reference source")
    return out


def deficit(value):
    return max(Fraction(0), 1 - value)


def episodes(calendar, values, threshold):
    """Episode boundaries with missing observations; never count gap days as observations."""
    lengths = []
    active = 0
    left = False
    interrupted = 0
    left_censored = 0
    recovered = 0
    prior = None
    for at in calendar:
        x = values.get(at)
        if x is None:
            if active:
                lengths.append(active)
                interrupted += 1
                active = 0
                left = False
            prior = None
            continue
        if deficit(x) >= threshold:
            if not active:
                left = prior is None
                if left:
                    left_censored += 1
            active += 1
        elif active:
            lengths.append(active)
            recovered += 1
            active = 0
            left = False
        prior = x
    right = bool(active)
    if active:
        lengths.append(active)
    return {"episodes_observed": len(lengths), "longest_observed_run": max(lengths, default=0),
            "left_censored_or_gap_start": left_censored, "gap_interrupted": interrupted,
            "observed_recoveries": recovered, "right_censored_at_end": right}


def profile(calendar, values):
    observed = [(at, values.get(at)) for at in calendar if values.get(at) is not None]
    supply = len(observed)
    if not supply:
        return {"calendar_days": len(calendar), "observed_days": 0, "missing_days": len(calendar),
                "metrics_withheld": True}
    mark = [v for _, v in observed]
    losses = sorted(deficit(v) for v in mark)
    # Exact empirical inverse CDF at 95%, with ceiling rank, no interpolation.
    rank = (95 * supply + 99) // 100
    result = {"calendar_days": len(calendar), "observed_days": supply, "missing_days": len(calendar) - supply,
              "metrics_withheld": False, "minimum_reference": rational(min(mark)),
              "max_below_par": rational(max(losses)), "p95_observed_below_par": rational(losses[rank - 1]),
              "mean_observed_below_par": rational(sum(losses, Fraction(0)) / supply), "thresholds": []}
    for threshold in THRESHOLDS:
        count = sum(deficit(v) >= threshold for v in mark)
        result["thresholds"].append({"threshold": rational(threshold), "observed_days_at_or_below": count,
                                     "observed_fraction": rational(Fraction(count, supply)),
                                     **episodes(calendar, values, threshold)})
    return result


def audit_reference_stress(root: Path, manifest):
    exact_fields(manifest, {"schema", "purpose", "provider", "source_archive_git_sha", "window_start",
                            "window_end", "sources"})
    if (manifest["schema"] != SCHEMA or manifest["purpose"] != "private-noncommercial-retrospective-research"
            or manifest["provider"] != "Coin Metrics, Inc. community archive"):
        raise ValueError("restricted private historical research manifest required")
    revision = manifest["source_archive_git_sha"]
    if type(revision) is not str or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("explicit archive Git identity required (not authenticity)")
    start, end = day(manifest["window_start"]), day(manifest["window_end"])
    length = (end - start).days + 1
    if not 1 <= length <= 10000:
        raise ValueError("window outside bounded range")
    entries = manifest["sources"]
    if type(entries) is not list or not 2 <= len(entries) <= 6:
        raise ValueError("two to six declared reference sources required")
    calendar = tuple(start + timedelta(days=i) for i in range(length))
    series = {}
    for entry in entries:
        values = read_series(root, entry)
        label = entry["label"]
        if label in series:
            raise ValueError("duplicate source label")
        series[label] = values
    all_common = [at for at in calendar if all(v.get(at) is not None for v in series.values())]
    composite = {at: sum((v[at] for v in series.values()), Fraction(0)) / len(series) for at in all_common}
    simultaneous = []
    for t in THRESHOLDS:
        n_any = sum(any(deficit(v[at]) >= t for v in series.values()) for at in all_common)
        n_all = sum(all(deficit(v[at]) >= t for v in series.values()) for at in all_common)
        simultaneous.append({"threshold": rational(t), "any_label_below_par": n_any, "all_labels_below_par": n_all,
                             "common_support_days": len(all_common)})
    pair_rows = []
    labels = list(series)
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            support = [at for at in calendar if series[a].get(at) is not None and series[b].get(at) is not None]
            factors = [series[a][at] / series[b][at] for at in support]
            pair_rows.append({"base_reference": a, "denominator_reference": b, "matching_days": len(support),
                              "reference_ratio_min": rational(min(factors)) if factors else None,
                              "reference_ratio_max": rational(max(factors)) if factors else None,
                              "max_absolute_ratio_deviation": rational(max(abs(v - 1) for v in factors)) if factors else None})
    return {"schema": SCHEMA, "purpose": manifest["purpose"], "provider_attribution": manifest["provider"],
            "source_archive_git_sha_declared": revision, "source_files": entries,
            "window_start": start.isoformat(), "window_end": end.isoformat(), "calendar_days": length,
            "reference_profiles": {label: profile(calendar, v) for label, v in series.items()},
            "common_equal_par_units": profile(calendar, composite), "simultaneous": simultaneous,
            "reference_ratios": pair_rows, "commercial_use_authorized": False, "tradable_prices": False,
            "issuer_identity_established": False, "historical_first_availability_established": False,
            "notes": ["Dollar-normalized 1 is a stipulated comparison anchor, not an issuer promise.",
                      "Daily PriceUSD references and common dates are not bid/ask, actual quotes or simultaneous fills.",
                      "No interpolation; observed-day summaries are conditional on support.",
                      "Equal par units are a descriptive fictional basket, not an investable strategy.",
                      "CC BY-NC 4.0 source; keep all raw and derived values in private noncommercial research."]}
