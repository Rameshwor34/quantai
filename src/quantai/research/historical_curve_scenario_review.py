"""Local pinned Treasury shock windows, not historical portfolio performance.

No download, no raw source rows exported, no actual holdings or trading.
Outputs are private derived scenarios on historical capture-only quotations.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction as F
from pathlib import Path

from quantai.data.treasury_macro import RECEIPT_SHA256, SOURCES, Archive, load_pinned_sources

WINDOWS = (
    ("2008-financial-crisis", date(2008, 9, 12), date(2008, 10, 10)),
    ("2020-pandemic-stress", date(2020, 2, 21), date(2020, 3, 23)),
    ("2022-tightening", date(2022, 1, 3), date(2022, 6, 15)),
    ("2023-banking-stress", date(2023, 3, 8), date(2023, 3, 20)),
)
# Signed hypothetical nominal value change in USD minor per +1bp, not
# actual key-rate sensitivity or derived bond return. Same book every window.
PROFILES = {
    "long_end_concentrated": (-100, -400),
    "short_end_concentrated": (-400, -100),
    "stipulated_twist": (200, -200),
}
REFERENCE_NAV = 1_000_000
MAX_ABS_SHOCK_BP = 300
FACTORS = ("2 Yr", "10 Yr")


def q(v):
    return None if v is None else {"numerator": F(v).numerator, "denominator": F(v).denominator}


def _vector(archive, day):
    row = archive.rows.get(day)
    if row is None or any(row.get(k) is None for k in FACTORS):
        return None
    return tuple(F(row[k]) * 100 for k in FACTORS)


def _shock(before, after):
    return (
        None if before is None or after is None else tuple(b - a for a, b in zip(before, after, strict=True))
    )


def _mapping(shock, sensitivities):
    if shock is None or any(abs(x) > MAX_ABS_SHOCK_BP for x in shock):
        return None
    a, b = shock
    x, y = sensitivities
    short, long = x * a, y * b
    level = (a + b) / 2
    slope = b - a
    by_level = (x + y) * level
    by_slope = F(y - x, 2) * slope
    pnl = short + long
    if pnl != by_level + by_slope:
        raise ArithmeticError("exact independent level/slope attribution identity failed")
    return {
        "short_end_pnl_minor": q(short),
        "long_end_pnl_minor": q(long),
        "level_pnl_minor": q(by_level),
        "slope_pnl_minor": q(by_slope),
        "total_conditional_minor": q(pnl),
        "conditional_loss_fraction_of_stipulated_nav": q(-pnl / REFERENCE_NAV),
    }


def review_windows(archive: Archive, windows=WINDOWS):
    if archive.key != "nominal" or not set(FACTORS) <= set(archive.columns):
        raise ValueError("explicit comparable 2Y and 10Y nominal Treasury CMT quotes required")
    seen = set()
    output = []
    for ident, start, end in windows:
        if ident in seen or type(start) is not date or type(end) is not date or start >= end:
            raise ValueError("explicit unique ordered window endpoints required")
        seen.add(ident)
        labels = sorted(t for t in archive.rows if start <= t <= end)
        before, after = _vector(archive, start), _vector(archive, end)
        endpoint = _shock(before, after)
        vectors = [(t, _shock(before, _vector(archive, t))) for t in labels]
        unsupported = sum(v is None for _, v in vectors)
        outside = sum(v is not None and any(abs(x) > MAX_ABS_SHOCK_BP for x in v) for _, v in vectors)
        complete = (
            endpoint is not None
            and bool(labels)
            and labels[0] == start
            and labels[-1] == end
            and not unsupported
            and not outside
        )
        mappings = {}
        for name, exposure in PROFILES.items():
            end_map = _mapping(endpoint, exposure)
            # Max observed loss on coherent same-date shock vectors, not
            # independent factor extrema or undisclosed interpolated dates.
            maximum = None
            if complete:
                candidates = [(t, _mapping(v, exposure)) for t, v in vectors]
                worst = min(candidates, key=lambda kv: (F(**kv[1]["total_conditional_minor"]), kv[0]))
                maximum = {"source_date": worst[0].isoformat(), **worst[1]}
            mappings[name] = {
                "stipulated_minor_per_plus_one_bp": {"2Y": exposure[0], "10Y": exposure[1]},
                "endpoint_mapping": end_map,
                "maximum_observed_path_loss_mapping": maximum,
            }
        output.append(
            {
                "window_id": ident,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "source_date_label_count": len(labels),
                "date_labels_incomplete_two_factor": unsupported,
                "date_labels_outside_stipulated_linear_domain": outside,
                "exact_endpoints_supported": endpoint is not None,
                "complete_observed_path_support": complete,
                "endpoint_shock_bp": None
                if endpoint is None
                else {
                    "2Y": q(endpoint[0]),
                    "10Y": q(endpoint[1]),
                    "10Y_minus_2Y_change": q(endpoint[1] - endpoint[0]),
                },
                "profiles": mappings,
            }
        )
    return output


def audit(source_dir: Path):
    archives = load_pinned_sources(source_dir)
    result = {
        "schema": "quantai-private-historical-curve-scenario-v1",
        "scope": "Private retrospective archived indicative annual nominal CMT quote changes, NOT bond holding returns, actual positions, as-issued historical vintage, event causality or investment advice.",
        "source_pinned_receipt_sha256": RECEIPT_SHA256,
        "source_sha256": {x.key: x.sha256 for x in SOURCES},
        "source_capture_utc": archives["nominal"].captured_at.isoformat(),
        "stipulated_reference_nav_minor": REFERENCE_NAV,
        "absolute_linear_domain_bp": MAX_ABS_SHOCK_BP,
        "selection": "Four fixed date windows around stress/policy events; endpoints and profile sensitivities fixed before reading local archive. Source-label completeness only, no asserted exchange/federal business calendar.",
        "windows": review_windows(archives["nominal"]),
    }
    result["receipt_sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result
