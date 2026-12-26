"""Exact, bounded local fixture contract.

All money and per-lot prices are integer USD cents; quantity is integer lots.
Clocks are normalized UTC seconds. No credentials or network fields are admitted.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

MAX_EVENTS = 10_000
MAX_INSTRUMENTS = 32
MAX_MONEY = 10**12
# Conservative envelope: a quote fills at most MAX_LOTS on each side;
# MAX_EVENTS * 2 * MAX_LOTS * MAX_PRICE_CENTS <= 2e15 cents. Initial
# cash and marked holdings remain below the JS exact-integer ceiling.
MAX_LOTS = 10**5
MAX_PRICE_CENTS = 10**6
MAX_SAFE_INTEGER = 2**53-1
MAX_FIXTURE_BYTES = 4 * 1024 * 1024
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_SYMBOL = re.compile(r"[A-Z][A-Z0-9_-]{0,15}\Z")
_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


def integer(value, name: str, minimum: int = 0, maximum: int = MAX_MONEY) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"invalid bounded integer {name}")
    return value


def identifier(value, name: str, *, symbol: bool = False) -> str:
    if type(value) is not str or not (_SYMBOL if symbol else _ID).fullmatch(value):
        raise ValueError(f"invalid {name}")
    return value


def clock(value) -> str:
    if type(value) is not str or not _CLOCK.fullmatch(value):
        raise ValueError("clock must use canonical UTC seconds")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError("invalid observation clock") from None
    return value


def seconds(value: str) -> int:
    return int(datetime.strptime(clock(value), "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=UTC).timestamp())


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw: bytes):
    if type(raw) is not bytes or not raw or len(raw) > MAX_FIXTURE_BYTES:
        raise ValueError("invalid bounded JSON length")

    def pairs(items):
        result = {}
        for key, val in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = val
        return result

    def constant(_):
        raise ValueError("invalid JSON numeric constant")

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("invalid bounded JSON") from exc


def exact_fields(value, fields: set[str]) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise ValueError("unexpected or missing fields")
    return value


def choice(value, allowed: set[str], name: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ValueError(f"invalid {name}")
    return value


@dataclass(frozen=True, slots=True)
class Instrument:
    symbol: str
    lot_units: int
    tick_cents_per_lot: int
    currency: str

    def __post_init__(self):
        identifier(self.symbol, "symbol", symbol=True)
        integer(self.lot_units, "lot units", 1, MAX_LOTS)
        integer(self.tick_cents_per_lot, "tick", 1, MAX_PRICE_CENTS)
        choice(self.currency, {"USD"}, "currency")


@dataclass(frozen=True, slots=True)
class Policy:
    initial_cash_cents: int
    fee_cents_per_lot: int
    max_order_notional_cents: int
    max_gross_cents: int
    max_positions: int
    max_open_orders: int
    max_submissions_per_minute: int
    max_quote_age_seconds: int

    def __post_init__(self):
        integer(self.initial_cash_cents, "cash", 1)
        integer(self.fee_cents_per_lot, "fee", 0, 10**6)
        integer(self.max_order_notional_cents, "order limit", 1)
        integer(self.max_gross_cents, "gross limit", 1)
        integer(self.max_positions, "position limit", 1, MAX_INSTRUMENTS)
        integer(self.max_open_orders, "open order limit", 1, 100)
        integer(self.max_submissions_per_minute, "submit limit", 1, 100)
        integer(self.max_quote_age_seconds, "quote freshness", 1, 3600)


@dataclass(frozen=True, slots=True)
class Quote:
    symbol: str
    event_at: str
    observed_at: str
    bid_cents: int
    ask_cents: int
    bid_capacity_lots: int
    ask_capacity_lots: int

    def __post_init__(self):
        identifier(self.symbol, "symbol", symbol=True)
        if clock(self.event_at) > clock(self.observed_at):
            raise ValueError("quote event is in the future")
        integer(self.bid_cents, "bid", 1, MAX_PRICE_CENTS)
        integer(self.ask_cents, "ask", self.bid_cents, MAX_PRICE_CENTS)
        integer(self.bid_capacity_lots, "bid capacity", 0, MAX_LOTS)
        integer(self.ask_capacity_lots, "ask capacity", 0, MAX_LOTS)


@dataclass(frozen=True, slots=True)
class Submit:
    command_id: str
    at: str
    symbol: str
    side: str
    lots: int
    limit_cents: int
    tif: str

    def __post_init__(self):
        identifier(self.command_id, "command id")
        clock(self.at)
        identifier(self.symbol, "symbol", symbol=True)
        choice(self.side, {"buy", "sell"}, "side")
        integer(self.lots, "lots", 1, MAX_LOTS)
        integer(self.limit_cents, "limit", 1, MAX_PRICE_CENTS)
        choice(self.tif, {"DAY", "GTC"}, "TIF")


@dataclass(frozen=True, slots=True)
class Cancel:
    command_id: str
    at: str
    order_id: str

    def __post_init__(self):
        identifier(self.command_id, "command id")
        clock(self.at)
        identifier(self.order_id, "order id")


@dataclass(frozen=True, slots=True)
class Halt:
    command_id: str
    at: str

    def __post_init__(self):
        identifier(self.command_id, "command id")
        clock(self.at)


Event = Quote | Submit | Cancel | Halt
_KINDS = {"quote": Quote, "submit": Submit, "cancel": Cancel, "halt": Halt}


def event_document(event: Event) -> dict:
    kinds = {v: k for k, v in _KINDS.items()}
    if type(event) not in kinds:
        raise ValueError("unknown event type")
    return {"kind": kinds[type(event)], **asdict(event)}


def parse_event(value) -> Event:
    if type(value) is not dict:
        raise ValueError("event must be object")
    kind = choice(value.get("kind"), set(_KINDS), "event kind")
    cls = _KINDS[kind]
    fields = set(cls.__dataclass_fields__)
    exact_fields(value, fields | {"kind"})
    return cls(**{field: value[field] for field in fields})


def event_clock(event: Event) -> str:
    return event.observed_at if type(event) is Quote else event.at


@dataclass(frozen=True, slots=True)
class Fixture:
    instruments: tuple[Instrument, ...]
    policy: Policy
    events: tuple[Event, ...]

    def __post_init__(self):
        if (type(self.instruments) is not tuple or not 1 <= len(self.instruments) <= MAX_INSTRUMENTS
                or any(type(v) is not Instrument for v in self.instruments)
                or len({v.symbol for v in self.instruments}) != len(self.instruments)
                or type(self.policy) is not Policy or type(self.events) is not tuple
                or not 1 <= len(self.events) <= MAX_EVENTS
                or any(type(e) not in set(_KINDS.values()) for e in self.events)):
            raise ValueError("invalid bounded fixture")

    def document(self) -> dict:
        return {"schema": "quantai.paper.fixture.v1", "mode": "offline-paper",
                "instruments": [asdict(v) for v in self.instruments],
                "policy": asdict(self.policy), "events": [event_document(e) for e in self.events]}


def parse_fixture(value) -> Fixture:
    exact_fields(value, {"schema", "mode", "instruments", "policy", "events"})
    choice(value["schema"], {"quantai.paper.fixture.v1"}, "fixture schema")
    choice(value["mode"], {"offline-paper"}, "mode")
    instruments, events = value["instruments"], value["events"]
    if (type(instruments) is not list or not 1 <= len(instruments) <= MAX_INSTRUMENTS
            or type(events) is not list or not 1 <= len(events) <= MAX_EVENTS):
        raise ValueError("invalid bounded fixture length")
    return Fixture(tuple(Instrument(**exact_fields(v, set(Instrument.__dataclass_fields__)))
                         for v in instruments),
                   Policy(**exact_fields(value["policy"], set(Policy.__dataclass_fields__))),
                   tuple(parse_event(e) for e in events))
