"""Private matched Treasury/H.10 reference shocks and descriptive correlation.

Actual pinned retrospective source quotations, fixed fictional exposures,
no as-issued history, tradable FX, real portfolio or execution claim.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

from quantai.data.treasury_macro import RECEIPT_SHA256, SOURCES, load_pinned_sources
from quantai.research import fed_h10_broad_reference as h10
from quantai.research.historical_curve_scenario_review import (
    MAX_ABS_SHOCK_BP,
    PROFILES,
    WINDOWS,
    _mapping,
    _vector,
    q,
)

FACTOR_NAMES = ("nominal_2y_yield_bp", "nominal_10y_yield_bp", "broad_dollar_index_change_bp")
USD_SENSITIVITY = {"long_end_concentrated": 150, "short_end_concentrated": -150, "stipulated_twist": 100}
MAX_ABS_DOLLAR_BP = 1000
# Each correlation comparison uses only prior dates relative to its named stress window.
PRIOR_WINDOWS = (
    ("prior-2008", date(2006, 1, 2), date(2007, 12, 31)),
    ("prior-2020", date(2016, 1, 1), date(2019, 12, 31)),
    ("prior-2022", date(2020, 1, 1), date(2021, 12, 31)),
    ("prior-2023", date(2022, 1, 1), date(2022, 12, 31)),
)
# 1/10000 bp resolution for covariance inputs only; exact raw tick ratios
# are used for path shocks and then rounded to this explicit grid for the
# moment calculation. Prevents unbounded rational denominator growth.
SCALE = 10000
REFERENCE_NAV = 1_000_000


def _valid_sources(archive, panel):
    if archive.key != "nominal" or not {"2 Yr", "10 Yr"} <= set(archive.columns):
        raise ValueError("explicit nominal matched Treasury sources required")
    if not isinstance(panel, dict) or not panel:
        raise ValueError("explicit H.10 source panel required")
    if any(
        type(d) is not date or d.weekday() >= 5 or (v is not None and (type(v) is not int or v <= 0))
        for d, v in panel.items()
    ):
        raise ValueError("H.10 weekday labels and positive exact index ticks required")


def _point(archive, panel, day):
    rates = _vector(archive, day)
    dollar = panel.get(day)
    return None if rates is None or dollar is None else (*rates, dollar)


def _delta(left, right):
    if left is None or right is None:
        return None
    return right[0] - left[0], right[1] - left[1], 10000 * (F(right[2], left[2]) - 1)


def _in_domain(v):
    return v is not None and max(abs(v[0]), abs(v[1])) <= MAX_ABS_SHOCK_BP and abs(v[2]) <= MAX_ABS_DOLLAR_BP


def _map(v, profile):
    if not _in_domain(v):
        return None
    rates = _mapping(v[:2], PROFILES[profile])
    dollar = USD_SENSITIVITY[profile] * v[2]
    total = F(**rates["total_conditional_minor"]) + dollar
    # Separate basis attribution from independent rate and dollar shocks;
    # level/slope are an alternative to 2Y/10Y, never additive again.
    if total != F(**rates["level_pnl_minor"]) + F(**rates["slope_pnl_minor"]) + dollar:
        raise ArithmeticError("joint factor attribution does not reconcile")
    return {
        "two_rate_factor_pnl_minor": rates["total_conditional_minor"],
        "dollar_index_factor_pnl_minor": q(dollar),
        "conditional_pnl_minor": q(total),
        "conditional_loss_fraction_of_stipulated_nav": q(-total / REFERENCE_NAV),
        "alternative_rate_level_pnl_minor": rates["level_pnl_minor"],
        "alternative_rate_slope_pnl_minor": rates["slope_pnl_minor"],
    }


def stress_windows(archive, panel, windows=WINDOWS):
    _valid_sources(archive, panel)
    result = []
    seen = set()
    for ident, start, end in windows:
        if ident in seen or type(start) is not date or type(end) is not date or start >= end:
            raise ValueError("unique chronological stress window required")
        seen.add(ident)
        # Union of Treasury source rows (including incomplete) and numeric
        # H.10 rows; H.10 ND without Treasury row is separately counted.
        treasury_labels = {d for d in archive.rows if start <= d <= end}
        h10_labels = {d for d in panel if start <= d <= end}
        dollar_numeric = {d for d in h10_labels if panel[d] is not None}
        labels = sorted(treasury_labels | dollar_numeric)
        paired = [(d, _delta(_point(archive, panel, start), _point(archive, panel, d))) for d in labels]
        endpoint = _delta(_point(archive, panel, start), _point(archive, panel, end))
        missing = sum(v is None for _, v in paired)
        outside = sum(v is not None and not _in_domain(v) for _, v in paired)
        complete = (
            bool(labels)
            and labels[0] == start
            and labels[-1] == end
            and endpoint is not None
            and not missing
            and not outside
        )
        profiles = {}
        for name in PROFILES:
            x = _map(endpoint, name)
            worst = None
            if complete:
                candidates = [(d, _map(v, name)) for d, v in paired]
                day, row = min(candidates, key=lambda t: (F(**t[1]["conditional_pnl_minor"]), t[0]))
                worst = {"source_date": day.isoformat(), **row}
            profiles[name] = {
                "stipulated_minor_per_bp": [*PROFILES[name], USD_SENSITIVITY[name]],
                "endpoint": x,
                "maximum_observed_joint_path_loss": worst,
            }
        result.append(
            {
                "id": ident,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "union_observed_or_treasury_source_labels": len(labels),
                "treasury_source_labels": len(treasury_labels),
                "h10_numeric_labels": len(dollar_numeric),
                "h10_nd_and_no_treasury_source_label": len(h10_labels - (treasury_labels | dollar_numeric)),
                "incomplete_three_factor_labels": missing,
                "outside_domain_labels": outside,
                "exact_endpoint_support": endpoint is not None,
                "complete_joint_observed_path": complete,
                "endpoint_shock_bp": None
                if endpoint is None
                else dict(zip(FACTOR_NAMES, map(q, endpoint), strict=True)),
                "profiles": profiles,
            }
        )
    return result


def _integer_point_change(s, e):
    raw = _delta(s, e)
    return None if raw is None else tuple(round(v * SCALE) for v in raw)


def _moment(rows):
    n = len(rows)
    if n < 2:
        return {
            "n": n,
            "means_bp": None,
            "covariance_bp2_exact": None,
            "correlation_12dp": None,
            "exact_covariance_psd": None,
            "status": "insufficient_complete_pairs",
        }
    totals = [sum(r[i] for r in rows) for i in range(3)]
    c = [
        [
            F(n * sum(r[i] * r[j] for r in rows) - totals[i] * totals[j], n * (n - 1) * SCALE * SCALE)
            for j in range(3)
        ]
        for i in range(3)
    ]
    a, b, d = c[0][0], c[1][1], c[2][2]
    u, v, w = c[0][1], c[0][2], c[1][2]
    if (
        min(a, b, d) < 0
        or min(a * b - u * u, a * d - v * v, b * d - w * w) < 0
        or a * b * d + 2 * u * v * w - a * w * w - b * v * v - d * u * u < 0
    ):
        raise ArithmeticError("exact covariance Gram matrix is not PSD")

    def dec(f):
        return Decimal(f.numerator) / Decimal(f.denominator)

    with localcontext() as ctx:
        ctx.prec = 60
        corr = [
            [
                None
                if not c[i][i] or not c[j][j]
                else format(
                    (dec(c[i][j]) / ((dec(c[i][i]) * dec(c[j][j])).sqrt())).quantize(
                        Decimal("0.000000000001")
                    ),
                    "f",
                )
                for j in range(3)
            ]
            for i in range(3)
        ]
    return {
        "n": n,
        "means_bp": [q(F(x, n * SCALE)) for x in totals],
        "covariance_bp2_exact": [[q(x) for x in row] for row in c],
        "correlation_12dp": corr,
        "exact_covariance_psd": True,
        "status": "descriptive_complete_pair_covariance",
    }


def prior_covariances(archive, panel, windows=PRIOR_WINDOWS):
    _valid_sources(archive, panel)
    result = []
    seen = set()
    for ident, start, end in windows:
        if ident in seen or type(start) is not date or type(end) is not date or start >= end:
            raise ValueError("unique fixed covariance window required")
        seen.add(ident)
        # Generate full weekday candidate axis, not consecutive observed
        # records. Never bridge missing weekday or ND (including holiday).
        days = [
            start + timedelta(days=i)
            for i in range((end - start).days + 1)
            if (start + timedelta(days=i)).weekday() < 5
        ]
        candidates = {1: 0, 3: 0}
        rows = {1: [], 3: []}
        missing = {1: 0, 3: 0}
        reasons = {
            1: {"start_only": 0, "end_only": 0, "both": 0},
            3: {"start_only": 0, "end_only": 0, "both": 0},
        }
        for left, right in zip(days[:-1], days[1:], strict=True):
            elapsed = (right - left).days
            if elapsed not in candidates:
                raise ArithmeticError("unexpected weekday adjacency")
            candidates[elapsed] += 1
            p1, p2 = _point(archive, panel, left), _point(archive, panel, right)
            change = _integer_point_change(p1, p2)
            if change is None:
                missing[elapsed] += 1
                why = "both" if p1 is None and p2 is None else "start_only" if p1 is None else "end_only"
                reasons[elapsed][why] += 1
            else:
                rows[elapsed].append(change)
        strata = {}
        for span in (1, 3):
            if (
                len(rows[span]) + missing[span] != candidates[span]
                or sum(reasons[span].values()) != missing[span]
            ):
                raise ArithmeticError("candidate pair accounting mismatch")
            strata[str(span)] = {
                "candidate_adjacent_weekday_pairs": candidates[span],
                "withheld_incomplete_endpoints": missing[span],
                "missing_endpoint_partition": reasons[span],
                **_moment(rows[span]),
            }
        result.append(
            {
                "id": ident,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "calendar_day_interval_strata": strata,
            }
        )
    return result


def audit(source_dir: Path, h10_dir: Path | None = None):
    archives = load_pinned_sources(source_dir)
    panel, info = h10.load(source_dir / "fed-h10-broad" if h10_dir is None else h10_dir)
    rebase = h10.rebase(panel)
    report = {
        "schema": "quantai-private-historical-joint-factor-review-v1",
        "scope": "Private retrospective same-date indicative annual Treasury yield and current-method broad dollar index references. No historical as-issued timing, tradable FX, actual exposures, causal structure or empirical portfolio performance.",
        "treasury_receipt_sha256": RECEIPT_SHA256,
        "treasury_source_sha256": {s.key: s.sha256 for s in SOURCES},
        "h10_receipt_sha256": h10.RECEIPT_SHA,
        "h10_data_sha256": h10.DATA_SHA,
        "treasury_captured_utc": archives["nominal"].captured_at.isoformat(),
        "h10_captured_utc": info["response_complete_utc"],
        "h10_current_method_rebase_check": rebase[
            "consistent_with_rebased_monthly_average_at_display_precision"
        ],
        "factor_order": list(FACTOR_NAMES),
        "stipulated_nav_minor": REFERENCE_NAV,
        "rate_domain_bp": MAX_ABS_SHOCK_BP,
        "dollar_domain_bp": MAX_ABS_DOLLAR_BP,
        "shock_scope": "Exact percent change from same-date opening H10 tick * 10000; yield deltas in bp. Different units only combined via independent stipulated sensitivities. No independent cross-factor extrema.",
        "correlation_scope": "Exact covariance of rounded 1/10000bp paired changes by fixed 1- or 3-calendar-day weekday intervals; no bridging missing weekdays, no pooling elapsed durations, no annualization. Correlation strings are rounded display, not PSD certificate; exact covariance is checked.",
        "stress_windows": stress_windows(archives["nominal"], panel),
        "prior_covariance_blocks": prior_covariances(archives["nominal"], panel),
    }
    report["receipt_sha256"] = hashlib.sha256(
        json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return report
