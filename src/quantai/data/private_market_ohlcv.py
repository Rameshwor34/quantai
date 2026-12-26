"""Bounded private OHLCV admission and declared-clock support audit, not a data feed."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from fractions import Fraction

from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-private-ohlcv-v1"
RECEIPT = "quantai-private-ohlcv-support-v1"
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
MAX_ROWS = 8192
MAX_INSTRUMENTS = 128
MAX_GRID_SLOTS = 50000
MAX_GRID_CELLS = 2_000_000
HEADER = "instrument,bar_start_utc,bar_end_utc,available_at_utc,open,high,low,close,volume"
DEC = re.compile(r"(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,12})?\Z")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
CLOCKS = ("capture_only", "retrospective_declared_row_availability")
INTERVALS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _keys(value: object, expected: set[str]) -> dict:
    require(type(value) is dict and set(value) == expected, "unexpected exact object schema")
    return value


def _object(pairs: list[tuple[str, object]]) -> dict:
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate metadata key")
        out[key] = value
    return out


def _bad(_: str) -> None:
    raise ValueError("nonfinite JSON constant")


def _pin(blob: bytes, expected: str, maximum: int) -> None:
    require(type(blob) is bytes and 0 < len(blob) <= maximum, "invalid bounded input size")
    require(type(expected) is str and SHA.fullmatch(expected) is not None
            and hashlib.sha256(blob).hexdigest() == expected, "independent input digest mismatch")


def _stamp(value: object) -> datetime:
    require(type(value) is str and STAMP.fullmatch(value) is not None, "canonical UTC seconds required")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid Gregorian UTC timestamp") from exc


def _identifier(value: object) -> str:
    require(type(value) is str and ID.fullmatch(value) is not None, "invalid instrument identifier")
    return value


def _decimal(value: str) -> Fraction:
    require(DEC.fullmatch(value) is not None, "invalid exact decimal string")
    return Fraction(value)


def _metadata(blob: bytes) -> tuple[dict, dict[str, tuple[str, str]], tuple[datetime, ...], datetime, timedelta]:
    try:
        loaded = json.loads(blob.decode("ascii"), object_pairs_hook=_object, parse_constant=_bad)
    except (UnicodeDecodeError, RecursionError, ValueError) as exc:
        raise ValueError("invalid strict ASCII metadata JSON") from exc
    meta = _keys(loaded, {"schema", "source_authorization", "timezone", "interval", "calendar",
                          "price_basis", "volume_basis", "availability_basis", "grid_start_utc",
                          "grid_end_exclusive_utc", "captured_at_utc", "instruments"})
    require(meta["schema"] == SCHEMA and meta["source_authorization"] == "user_owned_or_authorized"
            and meta["timezone"] == "UTC"
            and meta["availability_basis"] == "user_declared_row_availability_not_authenticated"
            and meta["volume_basis"] == "source_reported_nonnegative_units",
            "unsupported source, clock, volume or scope declarations")
    require(type(meta["interval"]) is str and meta["interval"] in INTERVALS
            and meta["calendar"] in ("utc_calendar_grid", "utc_weekday_daily_grid"),
            "unsupported interval/calendar")
    require(meta["calendar"] != "utc_weekday_daily_grid" or meta["interval"] == "1d",
            "weekday grid is nominal daily only")
    require(meta["price_basis"] in ("raw_unadjusted", "split_adjusted_capture_vintage", "total_return_adjusted_capture_vintage"),
            "unsupported corporate-action price basis")
    start, end, captured = (_stamp(meta[key]) for key in
                            ("grid_start_utc", "grid_end_exclusive_utc", "captured_at_utc"))
    seconds = INTERVALS[meta["interval"]]
    step = timedelta(seconds=seconds)
    require(start < end <= captured and (start - EPOCH) % step == timedelta(0)
            and (end - EPOCH) % step == timedelta(0), "invalid aligned grid bounds or capture time")
    slots = (end - start) // step
    require(0 < slots <= MAX_GRID_SLOTS, "grid slot bound exceeded")
    inst = meta["instruments"]
    require(type(inst) is list and 0 < len(inst) <= MAX_INSTRUMENTS, "invalid instrument universe")
    instruments = {}
    for item in inst:
        row = _keys(item, {"instrument", "price_currency", "volume_unit"})
        symbol = _identifier(row["instrument"])
        currency, unit = row["price_currency"], row["volume_unit"]
        require(symbol not in instruments and type(currency) is str and CURRENCY.fullmatch(currency) is not None
                and unit in ("shares", "base_asset_units", "contracts"), "duplicate instrument or invalid units")
        instruments[symbol] = (currency, unit)
    grid = tuple(start + n * step for n in range(slots)
                 if meta["calendar"] == "utc_calendar_grid" or (start + n * step).weekday() < 5)
    require(0 < len(grid) * len(instruments) <= MAX_GRID_CELLS, "empty or oversized declared support grid")
    return meta, instruments, grid, captured, step


def _lines(blob: bytes) -> list[str]:
    try:
        text = blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("ASCII CSV required") from exc
    if "\r" in text:
        require("\r" not in text.replace("\r\n", "") and "\n" not in text.replace("\r\n", ""),
                "mixed line endings")
        text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    require(lines and lines[0] == HEADER and 0 < len(lines)-1 <= MAX_ROWS,
            "unexpected CSV header or row count")
    return lines[1:]


@dataclass(frozen=True, slots=True)
class MarketBar:
    instrument: str
    bar_start: datetime
    bar_end: datetime
    declared_available_at: datetime
    price_currency: str
    volume_unit: str
    open: Fraction
    high: Fraction
    low: Fraction
    close: Fraction
    volume: Fraction


@dataclass(frozen=True, slots=True)
class AvailablePanel:
    rows: tuple[MarketBar, ...]
    clock: str
    as_of_utc: datetime
    captured_at: datetime
    price_basis: str
    actual_as_issued_verified: bool = False


def _validated_rows(csv_blob: bytes, instruments: dict[str, tuple[str, str]],
                    grid: tuple[datetime, ...], captured: datetime, step: timedelta) -> tuple[MarketBar, ...]:
    grid_set = set(grid)
    previous = None
    rows = []
    for line in _lines(csv_blob):
        cells = line.split(",")
        require(len(cells) == 9, "malformed CSV row")
        symbol = _identifier(cells[0])
        start, end, available = (_stamp(cell) for cell in cells[1:4])
        require(symbol in instruments and start in grid_set and end == start + step,
                "unknown instrument or bar outside declared grid")
        key = (start, symbol)
        require(previous is None or previous < key, "duplicate or noncanonical time/instrument order")
        previous = key
        require(end <= available <= captured, "availability precedes completion or exceeds capture")
        open_, high, low, close, volume = (_decimal(cell) for cell in cells[4:])
        require(min(open_, high, low, close) > 0 and low <= min(open_, close) <= max(open_, close) <= high,
                "inconsistent or nonpositive OHLC")
        currency, unit = instruments[symbol]
        rows.append(MarketBar(symbol, start, end, available, currency, unit, open_, high, low, close, volume))
    return tuple(rows)


def available_panel(csv_blob: bytes, metadata_blob: bytes, *, expected_csv_sha256: str,
                    expected_metadata_sha256: str, as_of_utc: str, clock: str) -> AvailablePanel:
    """Private typed rows available under this declared clock, never imputed or exported."""
    _pin(csv_blob, expected_csv_sha256, MAX_CSV_BYTES)
    _pin(metadata_blob, expected_metadata_sha256, MAX_METADATA_BYTES)
    require(clock in CLOCKS, "explicit availability clock required")
    meta, instruments, grid, captured, step = _metadata(metadata_blob)
    cutoff = _stamp(as_of_utc)
    require(clock == "capture_only" or meta["price_basis"] == "raw_unadjusted",
            "adjusted historical bars allowed only under capture-only clock")
    rows = _validated_rows(csv_blob, instruments, grid, captured, step)
    selected = tuple(row for row in rows if
                     (captured if clock == "capture_only" else row.declared_available_at) <= cutoff)
    return AvailablePanel(selected, clock, cutoff, captured, meta["price_basis"])


def audit(csv_blob: bytes, metadata_blob: bytes, *, expected_csv_sha256: str,
          expected_metadata_sha256: str, as_of_utc: str, clock: str) -> dict:
    _pin(csv_blob, expected_csv_sha256, MAX_CSV_BYTES)
    _pin(metadata_blob, expected_metadata_sha256, MAX_METADATA_BYTES)
    require(clock in CLOCKS, "explicit availability clock required")
    meta, instruments, grid, captured, step = _metadata(metadata_blob)
    cutoff = _stamp(as_of_utc)
    require(clock == "capture_only" or meta["price_basis"] == "raw_unadjusted",
            "adjusted historical bars allowed only under capture-only clock")
    observed = dict.fromkeys(instruments, 0)
    support = dict.fromkeys(instruments, 0)
    completed_observed = dict.fromkeys(instruments, 0)
    available_counts: dict[datetime, int] = {}
    zero_volume = zero_volume_available = 0
    for row in _validated_rows(csv_blob, instruments, grid, captured, step):
        symbol = row.instrument
        observed[symbol] += 1
        zero_volume += int(row.volume == 0)
        if row.bar_end <= cutoff:
            completed_observed[symbol] += 1
        effective = captured if clock == "capture_only" else row.declared_available_at
        if effective <= cutoff:
            support[symbol] += 1
            available_counts[row.bar_start] = available_counts.get(row.bar_start, 0) + 1
            zero_volume_available += int(row.volume == 0)
    completed = sum(start + step <= cutoff for start in grid)
    total_cells = len(grid) * len(instruments)
    eligible_cells = completed * len(instruments)
    obs = sum(observed.values())
    complete_obs = sum(completed_observed.values())
    available = sum(support.values())
    body = {
        "schema": RECEIPT,
        "scope": "private_local_declared_grid_and_availability_audit_only",
        "inputs": {"csv": {"bytes": len(csv_blob), "sha256": expected_csv_sha256},
                   "metadata": {"bytes": len(metadata_blob), "sha256": expected_metadata_sha256}},
        "declarations": {"interval": meta["interval"], "calendar": meta["calendar"],
                         "timezone": "UTC", "price_basis": meta["price_basis"], "volume_basis": meta["volume_basis"],
                         "source_authorization": "user_declared_not_verified", "currency_and_unit_pairs": len(set(instruments.values()))},
        "clock": {"mode": clock, "as_of_utc": as_of_utc, "capture_utc": meta["captured_at_utc"],
                  "actual_as_issued_verified": False},
        "coverage": {"instrument_count": len(instruments), "grid_slots": len(grid),
                     "grid_cells": total_cells, "observed_cells": obs, "missing_cells_in_capture": total_cells-obs,
                     "completed_grid_slots_as_of": completed, "completed_grid_cells_as_of": eligible_cells,
                     "completed_observed_cells_as_of": complete_obs, "missing_completed_cells_in_capture": eligible_cells-complete_obs,
                     "future_observed_cells_as_of": obs-complete_obs, "completed_but_unavailable_cells_as_of": complete_obs-available,
                     "available_cells_as_of": available, "fully_matched_slots_as_of": sum(n == len(instruments) for n in available_counts.values()),
                     "partially_matched_slots_as_of": sum(0 < n < len(instruments) for n in available_counts.values()),
                     "no_available_instrument_slots_as_of": completed-len(available_counts),
                     "zero_volume_observed_cells": zero_volume, "zero_volume_available_cells_as_of": zero_volume_available,
                     "min_available_cells_per_instrument": min(support.values()),
                     "max_available_cells_per_instrument": max(support.values()),
                     "instruments_without_available_rows": sum(n == 0 for n in support.values())},
        "limitations": [
            "source_rights_currency_units_and_row_availability_user_declared_not_independently_verified",
            "capture_clock_is_not_historical_first_release_and_retrospective_clock_is_not_as_issued",
            "adjusted_capture_vintage_not_admitted_under_retrospective_row_clock",
            "utc_calendar_or_nominal_weekday_grid_not_exchange_calendar_no_holiday_inference",
            "missing_cells_never_filled_zero_volume_distinct_from_missing",
            "no_price_returns_fx_conversion_volume_aggregation_forecast_or_trade",
            "no_proprietary_feed_no_commercial_redistribution_permission_claim",
        ],
    }
    body["body_sha256"] = hashlib.sha256(native.canonical_json(body)).hexdigest()
    return body


def receipt_bytes(csv_blob: bytes, metadata_blob: bytes, **kwargs: str) -> bytes:
    return native.canonical_json(audit(csv_blob, metadata_blob, **kwargs)) + b"\n"


def verify_receipt(receipt: bytes, csv_blob: bytes, metadata_blob: bytes, *,
                   expected_receipt_sha256: str, **kwargs: str) -> dict:
    _pin(receipt, expected_receipt_sha256, 32768)
    require(receipt == receipt_bytes(csv_blob, metadata_blob, **kwargs), "receipt recomputation mismatch")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_descriptive_support_recomputation"}
