"""Q054: documentary endpoint schedules, explicit cutoff and interval gates.

No inferred schedule is a historical receipt. H10 bilateral USD/EUR is not
the broad index; reference times are nominal methodology, not tick timestamps.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
BERLIN = ZoneInfo("Europe/Berlin")
FIXED_CET = timezone(timedelta(hours=1))
H10 = "https://www.federalreserve.gov/releases/h10/"
ECB = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
TREASURY = "https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology/"
NYFED = "https://www.newyorkfed.org/markets/reference-rates/"
GOOD_FRIDAY = "https://www.newyorkfed.org/markets/opolicy/operating_policy_240308a"
TARGET_CALENDAR = "https://www.ecb.europa.eu/paym/target/consolidation/profuse/shared/pdf/R2024.NOV_p1_fundamentals.en.pdf"


def _d(s: str) -> date:
    return date.fromisoformat(s)


# Six H10 archive documents, all five bilateral euro labels displayed as
# numeric in each. Only dates/presence are retained; no quoted values.
WEEKS = (
    ("2024-03-11", "2024-03-04"),
    ("2024-03-18", "2024-03-11"),
    ("2024-04-01", "2024-03-25"),
    ("2024-04-08", "2024-04-01"),
    ("2024-11-04", "2024-10-28"),
    ("2024-11-12", "2024-11-04"),
)
ECB_CLOSED = frozenset((_d("2024-03-29"), _d("2024-04-01")))


def _utc(d: datetime) -> datetime:
    if not isinstance(d, datetime) or d.tzinfo is None or d.utcoffset() is None:
        raise ValueError("timezone-aware clock required")
    return d.astimezone(UTC)


def _at(day: date, hour: int, minute: int, zone) -> datetime:
    return datetime.combine(day, time(hour, minute), zone).astimezone(UTC)


def _mins(a: datetime, b: datetime) -> int:
    # All method clock witnesses are at whole minutes.
    seconds = (b - a).total_seconds()
    if seconds % 60:
        raise ValueError("non-minute method clock")
    return int(seconds // 60)


@dataclass(frozen=True)
class CapturedInterval:
    """Caller-supplied exact interval lineage, not automatically authenticated."""

    series: str
    start: datetime
    end: datetime
    start_received: datetime
    end_received: datetime
    start_sha256: str
    end_sha256: str


def _check(x: CapturedInterval) -> tuple[datetime, datetime, datetime, datetime]:
    if not isinstance(x.series, str) or not x.series.strip() or any(
        not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h)
        for h in (x.start_sha256, x.end_sha256)
    ):
        raise ValueError("series identity and receipt pins required")
    start, end, first, last = map(_utc, (x.start, x.end, x.start_received, x.end_received))
    if not start < end or first < start or last < end:
        raise ValueError("invalid observation/receipt chronology")
    return start, end, first, last


def compare_captured_intervals(a: CapturedInterval, b: CapturedInterval, cutoff: datetime) -> dict:
    """Strict earlier-than-cutoff support, then exact matching UTC endpoints.

    No ability to infer actual timestamps from published nominal method times.
    The receipt pins identify caller-provided evidence; they are not verified
    against raw bytes by this pure comparison. No economic equivalence implied.
    """
    sa, ea, ra0, ra1 = _check(a)
    sb, eb, rb0, rb1 = _check(b)
    cut = _utc(cutoff)
    if max(ea, eb, ra0, ra1, rb0, rb1) >= cut:
        return {"status": "withheld", "reason": "not_strictly_known_before_cutoff"}
    if (sa, ea) != (sb, eb):
        return {"status": "withheld", "reason": "different_interval_endpoints"}
    return {"status": "matched_clock_only", "reason": None}


def _row(day: date, release: date) -> dict:
    h10 = _at(day, 12, 0, NEW_YORK)
    tsy = _at(day, 15, 30, NEW_YORK)
    h10_sched = _at(release, 16, 15, NEW_YORK)
    tsy_sched = _at(day, 18, 0, NEW_YORK)
    # ECB uses the notation CET; report BOTH civil-zone and literal fixed
    # offset interpretations, rather than assuming the historical exact timestamp.
    ecbs = {}
    for name, zone in (("frankfurt_civil", BERLIN), ("literal_cet", FIXED_CET)):
        if day in ECB_CLOSED:
            ecbs[name] = None
            continue
        ecb = _at(day, 14, 10, zone)
        ecb_sched = _at(day, 16, 0, zone)
        ecbs[name] = {
            "observation_proxy_utc": ecb.isoformat(),
            "usual_publication_proxy_utc": ecb_sched.isoformat(),
            "ecb_precedes_h10_minutes": _mins(ecb, h10),
            "ecb_precedes_treasury_minutes": _mins(ecb, tsy),
        }
    # Cutoff comparisons are schedule sensitivity, never data availability.
    cutoffs = {"same_day_1600_et": _at(day, 16, 0, NEW_YORK),
               "same_day_1830_et": _at(day, 18, 30, NEW_YORK),
               "release_day_1614_et": _at(release, 16, 14, NEW_YORK),
               "release_day_1616_et": _at(release, 16, 16, NEW_YORK)}
    return {
        "nominal_h10_schedule_strictly_before_cutoffs": {
            k: h10_sched < v for k, v in cutoffs.items()},
        "label": day.isoformat(), "h10_bilateral_numeric_in_document": True,
        "h10_document_date": release.isoformat(),
        "h10_document_url": H10 + release.strftime("%Y%m%d") + "/",
        "h10_noon_method_proxy_utc": h10.isoformat(),
        "h10_release_schedule_proxy_utc": h10_sched.isoformat(),
        "h10_method_to_release_proxy_minutes": _mins(h10, h10_sched),
        "treasury_quoting_method_proxy_utc": None if day == _d("2024-03-29") else tsy.isoformat(),
        "treasury_usual_publication_proxy_utc": None if day == _d("2024-03-29") else tsy_sched.isoformat(),
        "treasury_minus_h10_nominal_minutes": None if day == _d("2024-03-29") else _mins(h10, tsy),
        "ecb_schedule_state": "documented_TARGET_closure" if day in ECB_CLOSED else "conditional_workday_method",
        "ecb_time_interpretations": ecbs,
        "treasury_schedule_state": "withheld_repo_market_closure_warning" if day == _d("2024-03-29") else "conditional_trading_day_method",
        "treasury_actual_daily_row_verified": False,
        "ecb_actual_daily_row_verified": False,
        "h10_broad_exact_observation_endpoint": None,
        "actual_historical_receipt_utc": None,
        "historical_cutoff_eligible": False,
    }


def _pair(a: dict, b: dict) -> dict:
    a_day, b_day = (_d(x["label"]) for x in (a, b))
    h10 = _mins(datetime.fromisoformat(a["h10_noon_method_proxy_utc"]),
                datetime.fromisoformat(b["h10_noon_method_proxy_utc"]))
    clocks = {}
    for scheme in ("frankfurt_civil", "literal_cet"):
        x, y = (r["ecb_time_interpretations"][scheme] for r in (a, b))
        if x is None or y is None:
            clocks[scheme] = None
        else:
            ec = _mins(datetime.fromisoformat(x["observation_proxy_utc"]),
                       datetime.fromisoformat(y["observation_proxy_utc"]))
            clocks[scheme] = {"ecb_nominal_duration_minutes": ec, "h10_minus_ecb_duration_minutes": h10 - ec}
    return {"earlier": a_day.isoformat(), "later": b_day.isoformat(),
            "calendar_span_days": (b_day - a_day).days,
            "h10_nominal_duration_minutes": h10, "ecb_sensitivity": clocks,
            "actual_synchronous_interval_confirmed": False}


def review() -> dict:
    rows = [_row(_d(first) + timedelta(days=i), _d(rel))
            for rel, first in WEEKS for i in range(5)]
    pairs = [_pair(a, b) for a, b in zip(rows, rows[1:], strict=False)
             if (_d(b["label"]) - _d(a["label"])).days <= 5]
    schemes = {}
    for scheme in ("frankfurt_civil", "literal_cet"):
        gaps = Counter(str(r["ecb_time_interpretations"][scheme]["ecb_precedes_h10_minutes"])
                       for r in rows if r["ecb_time_interpretations"][scheme] is not None)
        duration_diff = sum(p["ecb_sensitivity"][scheme] is not None and
                            p["ecb_sensitivity"][scheme]["h10_minus_ecb_duration_minutes"] != 0
                            for p in pairs)
        schemes[scheme] = {"ecb_lead_minutes_histogram": dict(gaps), "unequal_nominal_duration_pairs": duration_diff}
    # From NY Fed dated notice, not from transactions: settlement and maturity
    # are dates only, and the publication exception is specific to these labels.
    exception = {"notice_date": "2024-03-08", "closed_repo_date": "2024-03-29",
                 "sofr_published_on_or_for_closed_date": False,
                 "obfr_publication_on_and_for_closed_date_documented": True,
                 "next_repo_publication_date": "2024-04-01",
                 "settlement_date": "2024-03-28", "maturity_date": "2024-04-01",
                 "settlement_to_maturity_calendar_days": 4,
                 "actual_transaction_timestamps": None, "actual_receipt_utc": None,
                 "source": GOOD_FRIDAY}
    body = {
        "schema": "quantai-reference-endpoint-clock-v1",
        "source_methods": {
            "h10_bilateral": H10 + "about.htm", "h10_release": H10,
            "treasury": TREASURY, "ecb": ECB, "target_closures": TARGET_CALENDAR,
            "sofr": NYFED + "sofr", "obfr": NYFED + "obfr",
            "nyfed_method": NYFED + "additional-information-about-reference-rates",
        },
        "rows": rows, "pairs": pairs, "ecb_clock_interpretation_sensitivity": schemes,
        "nyfed_good_friday_exception": exception,
        "h10_schedule_cutoff_counts_only": {
            name: sum(r["nominal_h10_schedule_strictly_before_cutoffs"][name] for r in rows)
            for name in rows[0]["nominal_h10_schedule_strictly_before_cutoffs"]},
        "counts": {"h10_document_labels": len(rows), "h10_documents": len(WEEKS),
                   "conditional_treasury_method_rows": sum(r["treasury_minus_h10_nominal_minutes"] is not None for r in rows),
                   "documented_ecb_closure_labels": sum(r["label"] in {d.isoformat() for d in ECB_CLOSED} for r in rows),
                   "pairs_within_five_calendar_days": len(pairs),
                   "historical_cutoff_eligible": 0, "confirmed_synchronous_intervals": 0},
        "limits": {"nominal_schedule_not_exact_observation": True,
                   "release_schedule_not_receipt": True, "h10_bilateral_not_broad": True,
                   "no_market_values_republished": True, "no_actual_cutoff_or_predictive_evidence": True,
                   "prior_35_calendar_direction_conflicts_not_recomputed": True},
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return {**body, "body_sha256": hashlib.sha256(raw.encode()).hexdigest()}
