"""Private caller-declared session ledger for neutral OHLCV, never an official calendar."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from quantai.data import private_market_ohlcv as market
from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-private-session-ledger-v1"
RECEIPT = "quantai-private-session-support-v1"
MAX_LEDGER_BYTES = 512 * 1024
MAX_CALENDARS = 32
MAX_SESSION_LABELS = 2000
MAX_GRID_CELLS = 200_000
CLOCKS = ("capture_only", "retrospective_declared_rows_and_calendar")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
TZ_LABEL = re.compile(r"[A-Za-z0-9_+/-]{1,64}\Z")
BASIS = ("raw_unadjusted", "split_adjusted_capture_vintage", "total_return_adjusted_capture_vintage")


@dataclass(frozen=True, slots=True)
class Session:
    calendar_id: str
    session_id: str
    label: date
    status: str
    opened: datetime | None
    closed: datetime | None


@dataclass(frozen=True, slots=True)
class SessionBar:
    bar: market.MarketBar
    calendar_id: str
    session_id: str
    session_label: date
    session_open: datetime
    session_close: datetime
    price_basis: str


@dataclass(frozen=True, slots=True)
class SessionPanel:
    rows: tuple[SessionBar, ...]
    clock: str
    as_of: datetime
    calendar_captured_at: datetime
    source_captured_at: datetime
    actual_as_issued_verified: bool = False


@dataclass(frozen=True, slots=True)
class Instrument:
    identifier: str
    calendar: str
    step: timedelta
    currency: str
    volume_unit: str
    price_basis: str


def _day(value: object) -> date:
    market.require(type(value) is str and DATE.fullmatch(value) is not None, "canonical session date required")
    return date.fromisoformat(value)


def _ledger(blob: bytes) -> tuple[dict, dict[str, tuple[Session, ...]], dict[str, Instrument], datetime, datetime]:
    try:
        doc = json.loads(blob.decode("ascii"), object_pairs_hook=market._object, parse_constant=market._bad)
    except (UnicodeDecodeError, RecursionError, ValueError) as exc:
        raise ValueError("invalid bounded strict session JSON") from exc
    doc = market._keys(doc, {"schema", "source_authorization", "calendar_authorization", "timezone",
                            "session_label_basis", "availability_basis", "source_captured_at_utc",
                            "calendar_captured_at_utc", "calendars", "instruments"})
    market.require(doc["schema"] == SCHEMA and doc["source_authorization"] == "user_owned_or_authorized"
                   and doc["calendar_authorization"] == "user_owned_or_authorized_declared_not_official"
                   and doc["timezone"] == "UTC" and doc["session_label_basis"] == "caller_declared_local_date_not_verified"
                   and doc["availability_basis"] == "user_declared_row_availability_not_authenticated",
                   "required source rights, UTC, calendar and label declarations absent")
    captured = market._stamp(doc["source_captured_at_utc"])
    calendar_capture = market._stamp(doc["calendar_captured_at_utc"])
    raw = doc["calendars"]
    market.require(type(raw) is list and 0 < len(raw) <= MAX_CALENDARS, "invalid calendar count")
    calendars = {}
    total_labels = 0
    for cal in raw:
        item = market._keys(cal, {"calendar_id", "timezone_label", "first_session_date", "last_session_date", "sessions"})
        key = market._identifier(item["calendar_id"])
        zone = item["timezone_label"]
        market.require(key not in calendars and type(zone) is str and TZ_LABEL.fullmatch(zone) is not None,
                       "duplicate calendar or invalid declared timezone label")
        first, last = _day(item["first_session_date"]), _day(item["last_session_date"])
        labels = (last - first).days + 1
        rows = item["sessions"]
        market.require(type(rows) is list and labels > 0 and len(rows) == labels
                       and total_labels+labels <= MAX_SESSION_LABELS, "missing or excessive declared session labels")
        total_labels += labels
        ids = set()
        previous_close = None
        sessions = []
        for i, value in enumerate(rows):
            row = market._keys(value, {"session_id", "session_date", "status", "open_utc", "close_utc"})
            sid, day = market._identifier(row["session_id"]), _day(row["session_date"])
            status = row["status"]
            market.require(day == first+timedelta(days=i) and sid not in ids,
                           "calendar labels must be contiguous and session IDs unique within calendar")
            ids.add(sid)
            if status == "open":
                opened, closed = market._stamp(row["open_utc"]), market._stamp(row["close_utc"])
                market.require(opened < closed <= opened+timedelta(days=1)
                               and (previous_close is None or previous_close <= opened)
                               and -1 <= (day-opened.date()).days <= 2
                               and -2 <= (day-closed.date()).days <= 1,
                               "invalid or overlapping UTC session")
                previous_close = closed
            else:
                market.require(status in ("caller_declared_holiday", "caller_declared_nontrading_day")
                               and row["open_utc"] is None and row["close_utc"] is None,
                               "closed session must be explicitly declared with null UTC interval")
                opened = closed = None
            sessions.append(Session(key, sid, day, status, opened, closed))
        calendars[key] = tuple(sessions)
    raw_inst = doc["instruments"]
    market.require(type(raw_inst) is list and 0 < len(raw_inst) <= market.MAX_INSTRUMENTS,
                   "invalid instrument count")
    instruments = {}
    for obj in raw_inst:
        row = market._keys(obj, {"instrument", "calendar_id", "interval", "price_currency", "volume_unit", "price_basis"})
        symbol, key = market._identifier(row["instrument"]), market._identifier(row["calendar_id"])
        currency, unit, basis = row["price_currency"], row["volume_unit"], row["price_basis"]
        market.require(symbol not in instruments and key in calendars and type(row["interval"]) is str
                       and row["interval"] in market.INTERVALS and type(currency) is str
                       and market.CURRENCY.fullmatch(currency) is not None and unit in ("shares", "base_asset_units", "contracts")
                       and basis in BASIS, "invalid calendar mapping, interval, units or basis")
        step = timedelta(seconds=market.INTERVALS[row["interval"]])
        for session in calendars[key]:
            if session.opened is not None:
                assert session.closed is not None
                market.require((session.closed-session.opened) % step == timedelta(0),
                               "session not divisible into exact declared interval")
        instruments[symbol] = Instrument(symbol, key, step, currency, unit, basis)
    market.require(set(calendars) == {i.calendar for i in instruments.values()}, "unused calendar declaration")
    return doc, calendars, instruments, captured, calendar_capture


def _grid(calendars: dict[str, tuple[Session, ...]], instruments: dict[str, Instrument]):
    """Bound before materializing: only open sessions produce interval slots."""
    expected = 0
    for instrument in instruments.values():
        for session in calendars[instrument.calendar]:
            if session.opened is not None:
                assert session.closed is not None
                expected += (session.closed-session.opened)//instrument.step
    market.require(0 < expected <= MAX_GRID_CELLS, "empty or oversized session support grid")
    # Only interval boundaries are retained; no prices or fabricated bar values.
    grid = {}
    for symbol, inst in instruments.items():
        for session in calendars[inst.calendar]:
            if session.opened is None:
                continue
            assert session.closed is not None
            for n in range((session.closed-session.opened)//inst.step):
                start = session.opened+n*inst.step
                grid[(start, symbol)] = session
    return grid


def _evaluate(source: bytes, ledger: bytes, *, expected_source_sha256: str,
              expected_ledger_sha256: str, as_of_utc: str, clock: str):
    market._pin(source, expected_source_sha256, market.MAX_CSV_BYTES)
    market._pin(ledger, expected_ledger_sha256, MAX_LEDGER_BYTES)
    market.require(clock in CLOCKS, "explicit session availability clock required")
    _, calendars, instruments, captured, calendar_capture = _ledger(ledger)
    cutoff = market._stamp(as_of_utc)
    market.require(clock == "capture_only" or all(i.price_basis == "raw_unadjusted" for i in instruments.values()),
                   "adjusted capture vintage cannot enter retrospective clock")
    grid = _grid(calendars, instruments)
    prior = None
    counts = {k: Counter() for k in calendars}
    session_counts = Counter()
    expected_map = Counter()
    observed_map = Counter()
    available_map = Counter()
    for (start, symbol), session in grid.items():
        tally = counts[session.calendar_id]
        tally["grid_cells"] += 1
        if start+instruments[symbol].step <= captured:
            tally["completed_cells_at_source_capture"] += 1
        expected_map[(session.calendar_id, session.session_id, symbol)] += 1
        if start+instruments[symbol].step <= cutoff:
            tally["completed_cells_as_of"] += 1
            session_counts[(session.calendar_id, session.session_id, symbol)] += 1
    selected = []
    for line in market._lines(source):
        cells = line.split(",")
        market.require(len(cells) == 9, "invalid neutral CSV row width")
        symbol = market._identifier(cells[0])
        start, end, available = (market._stamp(value) for value in cells[1:4])
        key = (start, symbol)
        market.require(prior is None or prior < key, "duplicate or noncanonical CSV order")
        prior = key
        session = grid.get(key)
        market.require(session is not None, "extra row outside declared instrument calendar session grid")
        inst = instruments[symbol]
        market.require(end == start+inst.step and end <= available <= captured, "bar end/availability mismatch")
        o, h, low, c, volume = (market._decimal(value) for value in cells[4:])
        market.require(min(o,h,low,c) > 0 and low <= min(o,c) <= max(o,c) <= h,
                       "invalid OHLC bounds or price")
        tally = counts[session.calendar_id]
        tally["observed_cells"] += 1
        tally["zero_volume_observed"] += int(volume == 0)
        session_key = (session.calendar_id, session.session_id, symbol)
        observed_map[session_key] += 1
        if end <= cutoff:
            tally["completed_observed_as_of"] += 1
        effective = max(captured, calendar_capture) if clock == "capture_only" else available
        if effective <= cutoff:
            tally["available_cells_as_of"] += 1
            tally["zero_volume_available_as_of"] += int(volume == 0)
            available_map[session_key] += 1
            bar = market.MarketBar(symbol,start,end,available,inst.currency,inst.volume_unit,o,h,low,c,volume)
            assert session.opened is not None and session.closed is not None
            selected.append(SessionBar(bar,session.calendar_id,session.session_id,session.label,
                                       session.opened,session.closed,inst.price_basis))
    coverage = []
    for ordinal, (key, sessions) in enumerate(calendars.items(), start=1):
        tally = counts[key]
        cell_keys = [k for k in expected_map if k[0] == key]
        coverage.append({
            "calendar_ordinal": ordinal,
            "instrument_count": sum(i.calendar == key for i in instruments.values()),
            "session_label_count": len(sessions),
            "open_session_count": sum(s.status == "open" for s in sessions),
            "declared_holiday_count": sum(s.status == "caller_declared_holiday" for s in sessions),
            "declared_nontrading_day_count": sum(s.status == "caller_declared_nontrading_day" for s in sessions),
            "overnight_utc_session_count": sum(s.opened is not None and s.closed is not None
                                              and s.opened.date() != s.closed.date() for s in sessions),
            "grid_cells": tally["grid_cells"], "observed_cells": tally["observed_cells"],
            "completed_cells_at_source_capture": tally["completed_cells_at_source_capture"],
            "uncompleted_cells_at_source_capture": tally["grid_cells"]-tally["completed_cells_at_source_capture"],
            "missing_cells_in_capture": tally["completed_cells_at_source_capture"]-tally["observed_cells"],
            "completed_cells_as_of": tally["completed_cells_as_of"],
            "completed_observed_as_of": tally["completed_observed_as_of"],
            "completed_missing_cells_as_of": tally["completed_cells_as_of"]-tally["completed_observed_as_of"],
            "future_observed_cells_as_of": tally["observed_cells"]-tally["completed_observed_as_of"],
            "completed_unavailable_cells_as_of": tally["completed_observed_as_of"]-tally["available_cells_as_of"],
            "available_cells_as_of": tally["available_cells_as_of"],
            "zero_volume_observed": tally["zero_volume_observed"],
            "zero_volume_available_as_of": tally["zero_volume_available_as_of"],
            "complete_instrument_sessions_in_capture": sum(observed_map[k] == expected_map[k] for k in cell_keys),
            "fully_available_completed_instrument_sessions_as_of": sum(
                session_counts[k] == expected_map[k] and available_map[k] == expected_map[k] for k in cell_keys),
        })
    panel = SessionPanel(tuple(selected), clock, cutoff, calendar_capture, captured)
    body = {"schema": RECEIPT, "scope": "private_caller_declared_session_support_only",
            "inputs": {"source_sha256": expected_source_sha256, "source_bytes": len(source),
                       "ledger_sha256": expected_ledger_sha256, "ledger_bytes": len(ledger)},
            "clock": {"mode": clock, "as_of_utc": as_of_utc, "source_capture_utc": captured.isoformat(),
                      "calendar_capture_utc": calendar_capture.isoformat(), "actual_as_issued_verified": False},
            "coverage": {"calendar_count": len(calendars), "instrument_count": len(instruments),
                         "grid_cells": len(grid), "available_cells_as_of": len(selected),
                         "calendars": coverage},
            "limitations": [
                "caller_declared_calendar_labels_utc_boundaries_and_rights_not_independently_verified",
                "holiday_and_nontrading_labels_are_not_inferred_or_official",
                "session_local_label_and_timezone_text_not_converted_or_validated_against_dst_database",
                "capture_only_requires_both_source_and_calendar_capture_retrospective_not_as_issued",
                "overnight_utc_count_includes_24h_midnight_close_no_exchange_equivalence_inferred",
                "missing_rows_never_imputed_extra_and_duplicate_rows_rejected",
                "no_market_returns_fx_conversion_trading_or_commercial_clearance",
            ]}
    body["body_sha256"] = hashlib.sha256(native.canonical_json(body)).hexdigest()
    return panel, body


def available_session_panel(source: bytes, ledger: bytes, **kwargs: str) -> SessionPanel:
    """Private typed available rows only, never filled or normalized to another calendar."""
    return _evaluate(source, ledger, **kwargs)[0]


def audit(source: bytes, ledger: bytes, **kwargs: str) -> dict:
    return _evaluate(source, ledger, **kwargs)[1]


def receipt_bytes(source: bytes, ledger: bytes, **kwargs: str) -> bytes:
    return native.canonical_json(audit(source, ledger, **kwargs)) + b"\n"


def verify_receipt(receipt: bytes, source: bytes, ledger: bytes, *, expected_receipt_sha256: str,
                   **kwargs: str) -> dict:
    market._pin(receipt, expected_receipt_sha256, 65536)
    market.require(receipt == receipt_bytes(source, ledger, **kwargs), "receipt recomputation mismatch")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_declared_support_recomputation"}
