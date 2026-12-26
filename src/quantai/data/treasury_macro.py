"""Pinned local U.S. Treasury macro audit; never evidence of historical first publication.

No market labels, trading, external fetches, raw rows export or data redistribution.
Rates are indicative government-published annual quotations, not holding-period returns.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
ARCHIVE_URL = "https://home.treasury.gov/interest-rates-data-csv-archive/"
METHODOLOGY_URL = "https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology/"
BILL_URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates"
REAL_URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve"
SEC_API_URL = "https://www.sec.gov/search-filings/edgar-application-programming-interfaces"
RECEIPT_SHA256 = "39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3"
MAX_BYTES = 5 * 1024 * 1024
Mode = Literal["capture_only", "retrospective_lag_emulation"]
LAGS = (1, 2, 7)
START, END = date(2016, 1, 1), date(2024, 12, 31)


@dataclass(frozen=True)
class SourceSpec:
    key: str
    filename: str
    columns: tuple[str, ...]
    sha256: str
    byte_count: int
    retrieved_utc: str
    start: date
    row_count: int

    @property
    def url(self) -> str:
        return f"https://home.treasury.gov/system/files/276/{self.filename}"

    @property
    def expected_receipt(self) -> dict:
        return {"source": self.url, "bytes": self.byte_count, "sha256": self.sha256,
                "retrieved_utc": self.retrieved_utc, "status": 200}


SOURCES = (
    SourceSpec("nominal", "yield-curve-rates-1990-2024.csv",
               ("1 Mo", "2 Mo", "3 Mo", "4 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"),
               "258a594eb64e9d21d9e8574b0b8580b0a5230dce56bb284ec6aa49a9a260897f", 555456,
               "2026-12-26T04:29:31.547234+00:00", date(1990, 1, 2), 8757),
    SourceSpec("bill", "bill-rates-2002-2024.csv",
               tuple(f"{w} WEEKS {k}" for w in (4, 8, 13, 17, 26, 52) for k in ("BANK DISCOUNT", "COUPON EQUIVALENT")),
               "331479ee87a56034528659b705f6dcc05ee8280f369ddb74562f0fe782ba6253", 303741,
               "2026-12-26T04:29:32.732513+00:00", date(2002, 1, 2), 5755),
    SourceSpec("real", "par-real-yield-curve-rates-2003-2024.csv",
               ("5 YR", "7 YR", "10 YR", "20 YR", "30 YR"),
               "55a48bf362a072fdddede21265e5d5e4e0c4fa21128b0437540b7afe0373ca4d", 180127,
               "2026-12-26T04:29:33.679551+00:00", date(2003, 1, 2), 5504),
)


@dataclass(frozen=True)
class Archive:
    key: str
    columns: tuple[str, ...]
    rows: dict[date, dict[str, Decimal | None]]
    captured_at: datetime


@dataclass(frozen=True)
class Observation:
    date: date
    value_bp: Decimal
    captured_at: datetime


@dataclass(frozen=True)
class Match:
    status: str
    observation: Observation | None = None
    previous: Observation | None = None


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("decision/capture must be an aware datetime")
    return value.astimezone(UTC)


def _bytes(root: Path, filename: str, expected: str, cap: int = MAX_BYTES) -> bytes:
    root = Path(root)
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("explicit regular source directory required")
    # No recursive discovery. Only exact filenames; refuse symlinks, junctions, and mutations.
    path = root / filename
    if not path.is_file() or path.is_symlink() or path.is_junction():
        raise ValueError(f"missing regular input: {filename}")
    before = path.stat()
    if before.st_size > cap:
        raise ValueError(f"source too large: {filename}")
    with path.open("rb") as handle:
        payload = handle.read(cap + 1)
    after = path.stat()
    if (len(payload) > cap or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) or hashlib.sha256(payload).hexdigest() != expected):
        raise ValueError(f"source identity mismatch: {filename}")
    return payload


def _date(text: str) -> date:
    if not re.fullmatch(r"(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12][0-9]|3[01])/[0-9]{2}", text):
        raise ValueError("noncanonical archive date")
    m, d, y = map(int, text.split("/"))
    out = date(1900 + y if y >= 90 else 2000 + y, m, d)
    if not date(1990, 1, 1) <= out <= END:
        raise ValueError("date outside fixed archive period")
    return out


def _rate(text: str) -> Decimal | None:
    if text == "":
        return None
    # Exact fixed-point percentage quotations including observed negative rates.
    if not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,6})?", text):
        raise ValueError("unexpected rate token")
    value = Decimal(text)
    if not value.is_finite() or not -100 < value < 100:
        raise ValueError("out-of-contract rate")
    return value


def parse_archive(payload: bytes, key: str, columns: tuple[str, ...], captured_at: datetime) -> Archive:
    if not payload or len(payload) > MAX_BYTES or key not in {"nominal", "real", "bill"}:
        raise ValueError("invalid archive payload")
    capture = _utc(captured_at)
    reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(reader, ())) != ("Date", *columns):
        raise ValueError("unexpected archive header")
    rows: dict[date, dict[str, Decimal | None]] = {}
    previous = date.max
    for line in reader:
        if len(line) != len(columns) + 1:
            raise ValueError("invalid row width")
        day = _date(line[0])
        if day >= previous or day in rows or day > capture.astimezone(NY).date():
            raise ValueError("duplicate, unordered or future source date")
        rows[day] = {name: _rate(token) for name, token in zip(columns, line[1:])}
        previous = day
    if not rows:
        raise ValueError("empty source archive")
    return Archive(key, columns, rows, capture)


def load_pinned_sources(root: Path) -> dict[str, Archive]:
    receipt = json.loads(_bytes(root, "source_receipt.json", RECEIPT_SHA256, cap=4096))
    if receipt != [spec.expected_receipt for spec in SOURCES]:
        raise ValueError("receipt does not match independent source pins")
    result = {}
    for spec in SOURCES:
        payload = _bytes(root, spec.filename, spec.sha256)
        if len(payload) != spec.byte_count:
            raise ValueError("unexpected archive length")
        source = parse_archive(payload, spec.key, spec.columns, datetime.fromisoformat(spec.retrieved_utc))
        if len(source.rows) != spec.row_count or min(source.rows) != spec.start or max(source.rows) != END:
            raise ValueError("unexpected pinned source coverage")
        result[spec.key] = source
    return result


def _number(value: Decimal) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("nonfinite decimal conversion")
    return result


def coverage(archive: Archive) -> dict:
    rows = archive.rows
    dates = sorted(rows)
    out = {}
    for field in archive.columns:
        valid = [(d, rows[d][field]) for d in dates if rows[d][field] is not None]
        before = sum(d < valid[0][0] for d in dates) if valid else len(dates)
        after = sum(d > valid[-1][0] for d in dates) if valid else 0
        internal = len(dates) - len(valid) - before - after
        # Interior missing runs are measured against *source observation dates*, never invented sessions.
        runs, run = [], 0
        for d in dates:
            if valid and valid[0][0] <= d <= valid[-1][0] and rows[d][field] is None:
                run += 1
            elif run:
                runs.append(run)
                run = 0
        if run:
            runs.append(run)
        out[field] = {
            "observed": len(valid), "missing": len(dates) - len(valid),
            "missing_before_first": before, "missing_after_last": after, "missing_between": internal,
            "longest_interior_source_row_gap": max(runs, default=0),
            "first_observed": valid[0][0].isoformat() if valid else None,
            "last_observed": valid[-1][0].isoformat() if valid else None,
            "minimum_percent": _number(min(v for _, v in valid)) if valid else None,
            "maximum_percent": _number(max(v for _, v in valid)) if valid else None,
            "negative_count": sum(v < 0 for _, v in valid),
            "zero_count": sum(v == 0 for _, v in valid),
        }
    return {"source_dates": len(dates), "first_date": dates[0].isoformat(), "last_date": dates[-1].isoformat(),
            "quote_units": "annual percentage points", "series": out}


# Fixed features are deliberately limited to matched-date differences and bill yield observations.
# Nominal-real par-yield spreads are not exact zero-coupon breakeven inflation.
FEATURES = {
    "nominal_10y_minus_2y_bp": (("nominal", "10 Yr"), ("nominal", "2 Yr")),
    "nominal_10y_minus_3mo_bp": (("nominal", "10 Yr"), ("nominal", "3 Mo")),
    "real_10y_minus_5y_bp": (("real", "10 YR"), ("real", "5 YR")),
    "nominal_minus_real_5y_bp": (("nominal", "5 Yr"), ("real", "5 YR")),
    "nominal_minus_real_10y_bp": (("nominal", "10 Yr"), ("real", "10 YR")),
    "nominal_minus_real_20y_bp": (("nominal", "20 Yr"), ("real", "20 YR")),
    "nominal_minus_real_30y_bp": (("nominal", "30 Yr"), ("real", "30 YR")),
    "bill_13w_coupon_minus_discount_bp": (("bill", "13 WEEKS COUPON EQUIVALENT"), ("bill", "13 WEEKS BANK DISCOUNT")),
    "bill_13w_coupon_yield_bp": (("bill", "13 WEEKS COUPON EQUIVALENT"),),
}


def build_features(sources: dict[str, Archive]) -> dict[str, tuple[Observation, ...]]:
    out = {}
    for name, legs in FEATURES.items():
        archives = [sources[key] for key, _ in legs]
        dates = set.intersection(*(set(a.rows) for a in archives))
        obs = []
        for day in sorted(dates):
            values = [sources[key].rows[day][field] for key, field in legs]
            if all(v is not None for v in values):
                percent = values[0] if len(values) == 1 else values[0] - values[1]
                obs.append(Observation(day, percent * 100, max(a.captured_at for a in archives)))
        out[name] = tuple(obs)
    return out


def available_at(observation: Observation, mode: Mode, lag_days: int | None = None) -> datetime:
    if mode == "capture_only" and lag_days is None:
        return _utc(observation.captured_at)
    if mode == "retrospective_lag_emulation" and type(lag_days) is int and lag_days in LAGS:
        # Treasury: usual 18:00 ET publication, delays possible. This is a deliberately
        # hypothetical next-(1, 2, 7)-local-calendar-day midnight proxy, not source evidence.
        return datetime.combine(observation.date + timedelta(days=lag_days), time.min, NY).astimezone(UTC)
    raise ValueError("invalid clock mode/lag combination")


class FeatureIndex:
    """Small deterministic bitemporal lookup, separate strict and hypothetical clocks."""

    def __init__(self, observations: tuple[Observation, ...], mode: Mode, lag_days: int | None = None):
        if not observations:
            raise ValueError("empty feature series")
        self.observations = observations
        self.available = tuple(available_at(o, mode, lag_days) for o in observations)
        if any(a.date >= b.date for a, b in zip(observations, observations[1:])):
            raise ValueError("observations must have unique increasing dates")
        if any(a > b for a, b in zip(self.available, self.available[1:])):
            raise ValueError("nonmonotone availability")
        if any(a < datetime.combine(o.date, time.min, NY).astimezone(UTC)
               for o, a in zip(observations, self.available)):
            raise ValueError("availability precedes source calendar date")

    def lookup(self, decision: datetime, max_age_days: int = 7) -> Match:
        decision = _utc(decision)
        if type(max_age_days) is not int or not 0 <= max_age_days <= 31:
            raise ValueError("invalid age cap")
        index = bisect_right(self.available, decision) - 1
        if index < 0:
            return Match("clock_unavailable")
        recent = self.observations[index]
        day = decision.astimezone(NY).date()
        age = (day - recent.date).days
        if age < 0:
            raise ValueError("future source date")
        if age > max_age_days:
            return Match("stale")
        previous = self.observations[index-1] if index > 0 else None
        if previous is not None and (day - previous.date).days > max_age_days:
            previous = None
        return Match("supported", recent, previous)


def _schedule(nominal: Archive) -> dict[str, tuple[datetime, ...]]:
    # A source-date equity-close proxy, not a verified NYSE calendar. Crypto UTC midnight
    # is a hypothetical evaluation clock, not an order schedule or actual market feed.
    common = tuple(d for d in sorted(nominal.rows) if START <= d <= END)
    days = tuple(START + timedelta(days=i) for i in range((END-START).days + 1))
    return {
        "equity_source_date_1600_ET_proxy": tuple(datetime.combine(d, time(16), NY) for d in common),
        "crypto_0000_UTC_calendar": tuple(datetime.combine(d, time.min, UTC) for d in days),
        "crypto_0000_UTC_same_date_labels": tuple(datetime.combine(d, time.min, UTC) for d in common),
    }


def summarize_schedule(index: FeatureIndex, decisions: tuple[datetime, ...]) -> dict:
    supported = stale = clock_unavailable = previous = 0
    age_max = 0
    for decision in decisions:
        match = index.lookup(decision)
        if match.status == "clock_unavailable":
            clock_unavailable += 1
        elif match.status == "stale":
            stale += 1
        elif match.observation is not None:
            supported += 1
            previous += int(match.previous is not None)
            age_max = max(age_max, (decision.astimezone(NY).date() - match.observation.date).days)
    return {"decisions": len(decisions), "supported": supported, "stale": stale,
            "clock_unavailable": clock_unavailable, "with_previous_within_age_cap": previous,
            "max_supported_age_local_calendar_days": age_max if supported else None}


def audit_treasury_macro(root: Path) -> dict:
    sources = load_pinned_sources(root)
    features = build_features(sources)
    schedules = _schedule(sources["nominal"])
    results = {}
    for name, observations in features.items():
        capture = FeatureIndex(observations, "capture_only")
        proxy = {str(lag): FeatureIndex(observations, "retrospective_lag_emulation", lag) for lag in LAGS}
        retrieved = max(o.captured_at for o in observations)
        results[name] = {
            "joint_source_dates": len(observations),
            "first_joint_date": observations[0].date.isoformat(),
            "last_joint_date": observations[-1].date.isoformat(),
            "minimum_basis_points": _number(min(o.value_bp for o in observations)),
            "maximum_basis_points": _number(max(o.value_bp for o in observations)),
            "capture_before_exact_last_join_capture": capture.lookup(retrieved - timedelta(microseconds=1)).status,
            "capture_exact_last_join_capture": capture.lookup(retrieved).status,
            "capture_only": {key: summarize_schedule(capture, clocks) for key, clocks in schedules.items()},
            "retrospective_lag_emulation": {
                lag: {key: summarize_schedule(idx, clocks) for key, clocks in schedules.items()}
                for lag, idx in proxy.items()
            },
        }
    result = {
        "schema_version": 1, "scope": "aggregate local research only; historical first-publication unavailable",
        "archive_index_url": ARCHIVE_URL, "methodology_url": METHODOLOGY_URL,
        "bill_method_url": BILL_URL, "real_method_url": REAL_URL,
        "source_receipt_sha256": RECEIPT_SHA256,
        "source_pins": {s.key: s.expected_receipt for s in SOURCES},
        "source_coverage": {name: coverage(a) for name, a in sources.items()},
        "source_bytes_total": sum(s.byte_count for s in SOURCES),
        "rights": {"free_retrieval": True, "commercial_redistribution_reviewed": False,
                   "scope": "local research only; report contains aggregate diagnostics, no raw records"},
        "methodology": {"market_inputs": "indicative bid quotations near 15:30 ET, not executed trades",
                        "nominal_usual_publication": "18:00 ET or later if delayed; actual clock not recorded",
                        "nominal_real_curve_change": "2021-12-06 Hermite to monotone convex",
                        "real_curve_series_break": "2008-12-01 change to recently auctioned TIPS knot points",
                        "nominal_minus_real": "matched-maturity par yield spread; not exact spot breakeven inflation",
                        "bill_quotations": "discount: par value, 360-day basis; coupon equivalent: purchase price, 365/366-day basis",
                        "bill_coupon_yield": "annual quoted proxy, not realized risk-free holding period return"},
        "schedule": {"start_date_label": START.isoformat(), "end_date_label": END.isoformat(),
                     "equity_close_is_nominal_source_date_proxy_not_exchange_calendar": True,
                     "crypto_utc_midnight_is_hypothetical_clock": True,
                     "max_age_local_calendar_days": 7, "retrospective_lags_days": list(LAGS),
                     "previous_definition": "previous jointly observed eligible date within same age cap, not assumed adjacent",
                     "lag_proxy_not_true_vintage": True},
        "features": results,
        "sec": {"status": "blocked_http_403", "scope": "bulk and per-company endpoints attempted by parent; no payload admitted",
                "alternative_documentation": SEC_API_URL,
                "required": "join accession-level company facts to submissions acceptance clocks, separate observed capture from retrospective proxy",
                "no_retry_or_access_bypass": True},
        "registered_holdout_reopened": False, "forecast_performance_evaluated": False,
        "live_trading": False,
    }
    canonical = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    result["aggregate_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return result
