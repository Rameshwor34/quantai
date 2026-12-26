"""Bounded ECB EUR reference-rate admission and aggregate diagnostics.

These reference rates are not executable prices. A retrieved historical archive
does not prove that the same bytes were available on the historical date.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from zoneinfo import ZoneInfo

SOURCE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
ECB_REFERENCE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
ECB_TERMS = "https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html"
ARCHIVE_SHA = "94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd"
RECEIPT_SHA = "9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8"
MEMBER = "eurofxref-hist.csv"
CURRENCIES = tuple("USD JPY BGN CYP CZK DKK EEK GBP HUF LTL LVL MTL PLN ROL RON SEK SIT SKK CHF ISK NOK HRK RUB TRL TRY AUD BRL CAD CNY HKD IDR ILS INR KRW MXN MYR NZD PHP SGD THB ZAR".split())
HEADER = ("Date", *CURRENCIES, "")
MAX_ZIP_BYTES = 8 * 1024 * 1024
MAX_CSV_BYTES = 32 * 1024 * 1024
MAX_ROWS = 20000
RATE = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,12})?\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")


@dataclass(frozen=True)
class ReferenceRow:
    day: date
    rates: Mapping[str, Fraction | None]


@dataclass(frozen=True)
class Archive:
    rows: tuple[ReferenceRow, ...]
    capture: datetime
    zip_digest: str
    receipt_digest: str
    csv_digest: str
    zip_bytes: int
    csv_bytes: int


def _require_hash(value: str) -> None:
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError("expected lowercase SHA-256 digest")


def _read_pinned(path: Path, expected: str, limit: int) -> bytes:
    _require_hash(expected)
    if path.is_symlink() or not path.is_file():
        raise ValueError("a regular source file is required")
    with path.open("rb") as inp:
        payload = inp.read(limit + 1)
    if not payload or len(payload) > limit:
        raise ValueError("source file size outside bound")
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("source SHA-256 mismatch")
    return payload


def _utc(text: str) -> datetime:
    if not isinstance(text, str) or not text.endswith("+00:00"):
        raise ValueError("source retrieval timestamp must be explicit UTC")
    value = datetime.fromisoformat(text)
    if value.utcoffset() != timedelta(0) or value.isoformat() != text:
        raise ValueError("noncanonical retrieval timestamp")
    return value


def _strict_object(pairs: list[tuple[str, object]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate receipt key")
        result[key] = value
    return result


def parse_csv(data: bytes, capture: datetime) -> tuple[ReferenceRow, ...]:
    """Parse the exact historical schema (including ECB's empty terminal column)."""
    if not data or len(data) > MAX_CSV_BYTES:
        raise ValueError("CSV size outside bound")
    try:
        content = data.decode("ascii")
    except UnicodeError as exc:
        raise ValueError("CSV must be ASCII") from exc
    try:
        table = csv.reader(io.StringIO(content, newline=""), strict=True)
        if tuple(next(table, ())) != HEADER:
            raise ValueError("unexpected exact ECB CSV schema")
        rows: list[ReferenceRow] = []
        prior: date | None = None
        for cells in table:
            if len(rows) >= MAX_ROWS or len(cells) != len(HEADER) or cells[-1]:
                raise ValueError("CSV row size/count or terminal placeholder mismatch")
            if not ISO_DAY.fullmatch(cells[0]):
                raise ValueError("date is not canonical ISO")
            day = date.fromisoformat(cells[0])
            if day < date(1999, 1, 4) or day > capture.date() or day.weekday() >= 5:
                raise ValueError("date outside era, capture, or weekday schedule")
            if prior is not None and day >= prior:
                raise ValueError("dates must be unique and strictly descending")
            prior = day
            values: dict[str, Fraction | None] = {"EUR": Fraction(1)}
            for currency, cell in zip(CURRENCIES, cells[1:-1], strict=True):
                if cell == "N/A":
                    values[currency] = None
                else:
                    if not RATE.fullmatch(cell):
                        raise ValueError("invalid positive reference rate")
                    rate = Fraction(cell)
                    if rate <= 0:
                        raise ValueError("non-positive reference rate")
                    values[currency] = rate
            if all(values[currency] is None for currency in CURRENCIES):
                raise ValueError("row contains no observed reference rates")
            rows.append(ReferenceRow(day, MappingProxyType(values)))
    except csv.Error as exc:
        raise ValueError("malformed CSV") from exc
    if not rows:
        raise ValueError("empty ECB history")
    return tuple(reversed(rows))


def load_archive(path: Path, receipt_path: Path, expected_sha: str, expected_receipt: str) -> Archive:
    """Read only a source and receipt independently pinned by SHA-256."""
    archive = _read_pinned(path, expected_sha, MAX_ZIP_BYTES)
    receipt_data = _read_pinned(receipt_path, expected_receipt, 64 * 1024)
    receipt = json.loads(receipt_data, object_pairs_hook=_strict_object)
    if not isinstance(receipt, dict) or set(receipt) != {
        "source", "bytes", "sha256", "retrieved_utc", "members"
    }:
        raise ValueError("unexpected receipt schema")
    if (
        receipt["source"] != SOURCE
        or type(receipt["bytes"]) is not int
        or receipt["bytes"] != len(archive)
        or receipt["sha256"] != expected_sha
    ):
        raise ValueError("archive receipt identity mismatch")
    capture = _utc(receipt["retrieved_utc"])
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        infos = zf.infolist()
        if len(infos) != 1:
            raise ValueError("archive must contain one member")
        info = infos[0]
        unix_type = stat.S_IFMT(info.external_attr >> 16)
        if (
            info.filename != MEMBER
            or info.is_dir()
            or unix_type not in (0, stat.S_IFREG)
            or info.flag_bits & 1
            or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            or not 0 < info.file_size <= MAX_CSV_BYTES
        ):
            raise ValueError("unexpected, encrypted or oversized ZIP member")
        member = {"name": MEMBER, "bytes": info.file_size, "compressed": info.compress_size}
        members = receipt["members"]
        if (
            not isinstance(members, list)
            or len(members) != 1
            or not isinstance(members[0], dict)
            or type(members[0].get("bytes")) is not int
            or type(members[0].get("compressed")) is not int
            or members[0] != member
        ):
            raise ValueError("member receipt mismatch")
        with zf.open(info) as inp:
            csv_data = inp.read(MAX_CSV_BYTES + 1)
    if len(csv_data) != info.file_size:
        raise ValueError("ZIP member size mismatch")
    return Archive(
        parse_csv(csv_data, capture),
        capture,
        expected_sha,
        expected_receipt,
        hashlib.sha256(csv_data).hexdigest(),
        len(archive),
        len(csv_data),
    )


def cross_rate(row: ReferenceRow, base: str, quote: str) -> Fraction | None:
    """Return quote-currency units per one base-currency unit, exactly."""
    if base == quote or base not in row.rates or quote not in row.rates:
        raise ValueError("distinct known currencies required")
    left, right = row.rates[base], row.rates[quote]
    return None if left is None or right is None else right / left


def available_at(row: ReferenceRow, capture: datetime, mode: str, lag_days: int = 1) -> datetime:
    """Capture-only actual snapshot or explicitly synthetic release-clock proxy."""
    if capture.tzinfo is None or capture.utcoffset() != timedelta(0):
        raise ValueError("capture must be UTC-aware")
    if type(lag_days) is not int or lag_days not in (1, 2, 7):
        raise ValueError("supported retrospective lags are 1, 2, 7 days")
    if mode == "capture_only":
        return capture.astimezone(UTC)
    if mode != "retrospective_emulation":
        raise ValueError("unsupported availability mode")
    return datetime.combine(
        row.day + timedelta(days=lag_days), time.min, ZoneInfo("Europe/Berlin")
    ).astimezone(UTC)


def asof_cross(
    history: Archive,
    issue: datetime,
    base: str,
    quote: str,
    mode: str,
    *,
    lag_days: int = 1,
    max_age_days: int = 4,
) -> tuple[date, Fraction] | None:
    """Use latest eligible row only; never bridge unavailable currency by backfill."""
    if issue.tzinfo is None or issue.utcoffset() is None:
        raise ValueError("issue instant requires timezone")
    if type(max_age_days) is not int or not 0 <= max_age_days <= 31:
        raise ValueError("maximum age out of range")
    if base == quote or base not in (*CURRENCIES, "EUR") or quote not in (*CURRENCIES, "EUR"):
        raise ValueError("distinct known currencies required")
    available_at(history.rows[-1], history.capture, mode, lag_days)
    issue_day = issue.astimezone(ZoneInfo("Europe/Berlin")).date()
    for row in reversed(history.rows):
        if row.day > issue_day or available_at(row, history.capture, mode, lag_days) > issue:
            continue
        if (issue_day - row.day).days > max_age_days:
            return None
        rate = cross_rate(row, base, quote)
        return None if rate is None else (row.day, rate)
    return None


def coverage(rows: tuple[ReferenceRow, ...]) -> dict:
    result = {}
    for code in CURRENCIES:
        observed = [idx for idx, row in enumerate(rows) if row.rates[code] is not None]
        if not observed:
            result[code] = {"observations": 0, "first": None, "last": None,
                            "before": None, "inside_missing": None, "after": None, "runs": 0}
            continue
        first, last = observed[0], observed[-1]
        result[code] = {
            "observations": len(observed),
            "first": rows[first].day.isoformat(),
            "last": rows[last].day.isoformat(),
            "before": first,
            "inside_missing": last - first + 1 - len(observed),
            "after": len(rows) - 1 - last,
            "runs": 1 + sum(b > a + 1 for a, b in pairwise(observed)),
        }
    return result


def _fraction_string(value: Fraction | None) -> str | None:
    return None if value is None else f"{value.numerator}/{value.denominator}"


def pair_diagnostic(rows: tuple[ReferenceRow, ...], base: str, quote: str) -> dict:
    """Compare adjacent source dates only, skip absent quotes and gaps >4 days."""
    rates = [cross_rate(row, base, quote) for row in rows]
    absent = sum(value is None for value in rates)
    valid_pairs = missing_pairs = long_gap_pairs = 0
    low: Fraction | None = None
    high: Fraction | None = None
    for idx, (a, b) in enumerate(pairwise(rates)):
        if a is None or b is None:
            missing_pairs += 1
            continue
        if (rows[idx + 1].day - rows[idx].day).days > 4:
            long_gap_pairs += 1
            continue
        ret = b / a - 1
        valid_pairs += 1
        low = ret if low is None else min(low, ret)
        high = ret if high is None else max(high, ret)
    reciprocal_errors = sum(
        value * cross_rate(row, quote, base) != 1
        for row, value in zip(rows, rates, strict=True)
        if value is not None
    )
    return {
        "base": base,
        "quote": quote,
        "joint_observations": len(rows) - absent,
        "missing_observations": absent,
        "adjacent_return_count": valid_pairs,
        "adjacent_missing_count": missing_pairs,
        "adjacent_long_gap_count": long_gap_pairs,
        "minimum_return_exact": _fraction_string(low),
        "maximum_return_exact": _fraction_string(high),
        "reciprocity_violations": reciprocal_errors,
    }


def audit(history: Archive) -> dict:
    """Aggregate-only witness; no raw time series or claims of executable fills."""
    rows = history.rows
    pairs = [("EUR", "USD"), ("USD", "JPY"), ("GBP", "USD"),
             ("USD", "CHF"), ("USD", "RUB"), ("EUR", "HRK")]
    joint = [pair_diagnostic(rows, a, b) for a, b in pairs]
    cov = coverage(rows)
    # These dates are purely mechanical disclosure of clock policy, not a
    # verified publication timestamp or strategy assessment.
    clocks = {}
    for lag in (1, 2, 7):
        clocks[str(lag)] = {
            "eligible_at_capture": sum(
                available_at(row, history.capture, "retrospective_emulation", lag)
                <= history.capture for row in rows
            ),
            "same_local_date_availability": sum(
                available_at(row, history.capture, "retrospective_emulation", lag)
                .astimezone(ZoneInfo("Europe/Berlin")).date() == row.day for row in rows
            ),
        }
    return {
        "schema": "quantai-ecb-reference-fx-audit-v1",
        "scope": "local retrospective reference-rate coverage; no trade prices or actual historical vintages",
        "source": SOURCE,
        "reference": ECB_REFERENCE,
        "terms": ECB_TERMS,
        "rights": "ECB attribution, modification and free-source disclosures apply; commercial review required",
        "source_sha256": history.zip_digest,
        "source_receipt_sha256": history.receipt_digest,
        "csv_sha256": history.csv_digest,
        "zip_bytes": history.zip_bytes,
        "csv_bytes": history.csv_bytes,
        "captured_utc": history.capture.isoformat(),
        "rows": len(rows),
        "first": rows[0].day.isoformat(),
        "last": rows[-1].day.isoformat(),
        "currency_columns": len(CURRENCIES),
        "complete_currency_columns": sum(x["observations"] == len(rows) for x in cov.values()),
        "coverage": cov,
        "pairs": joint,
        "clock": {
            "capture_only_available_before_capture": 0,
            "capture_only_available_at_capture": len(rows),
            "retrospective_emulation": clocks,
            "publication_time": "unknown per dated record; ECB usual update about 16 CET, inputs about 14:10 CET",
            "historical_as_issued_verified": False,
        },
        "units": "source: currency units per EUR; cross: quote units per base",
    }


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
