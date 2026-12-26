"""Strict fixed-basket valuation fixture contract.

Local monetary values are integer declared minor units. FX is a positive
rational major-to-major rate. No trades, borrowing, shorts, or market access.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from fractions import Fraction

MAX_CURRENCIES = 16
MAX_POSITIONS = 64
MAX_RECORDS = 4096
MAX_SCENARIOS = 16
MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_MINOR = 10**12
MAX_QUANTITY = 10**6
MAX_RATIO = 10**9
_CODE = re.compile(r"[A-Z]{3}\Z")
_SYMBOL = re.compile(r"[A-Z][A-Z0-9_-]{0,31}\Z")
_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


def bounded_int(value, name, low=0, high=MAX_MINOR):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"invalid bounded integer: {name}")
    return value


def code(value):
    if type(value) is not str or not _CODE.fullmatch(value):
        raise ValueError("invalid declared currency code")
    return value


def symbol(value):
    if type(value) is not str or not _SYMBOL.fullmatch(value):
        raise ValueError("invalid declared instrument/scenario name")
    return value


def clock(value):
    if type(value) is not str or not _CLOCK.fullmatch(value):
        raise ValueError("canonical UTC seconds required")
    try:
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError("invalid UTC clock") from None
    return dt.replace(tzinfo=UTC)


def age(later, earlier):
    return int((clock(later)-clock(earlier)).total_seconds())


def canonical(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=True,
                      sort_keys=True, separators=(",", ":")).encode("ascii")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_INPUT_BYTES:
        raise ValueError("invalid bounded fixture size")

    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON field")
            out[key] = value
        return out

    def constant(_):
        raise ValueError("nonfinite numeric constant")

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("malformed bounded JSON") from exc


def fields(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("unexpected/missing fixture fields")
    return value


def array(value, maximum, *, minimum=0):
    if type(value) is not list or not minimum <= len(value) <= maximum:
        raise ValueError("invalid bounded fixture list")
    return value


def ratio(numerator, denominator):
    bounded_int(numerator, "ratio numerator", 1, MAX_RATIO)
    bounded_int(denominator, "ratio denominator", 1, MAX_RATIO)
    return Fraction(numerator, denominator)


def rational(value: Fraction | int | None):
    if value is None:
        return None
    value = Fraction(value)
    # Exact arithmetic crosses language boundaries as strings, never binary floats.
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


@dataclass(frozen=True, slots=True)
class Currency:
    code: str
    minor_digits: int

    def __post_init__(self):
        code(self.code)
        bounded_int(self.minor_digits, "currency minor digits", 0, 4)


@dataclass(frozen=True, slots=True)
class Cash:
    currency: str
    minor: int

    def __post_init__(self):
        code(self.currency)
        bounded_int(self.minor, "cash; no borrowing")


@dataclass(frozen=True, slots=True)
class Position:
    symbol: str
    currency: str
    units: int

    def __post_init__(self):
        symbol(self.symbol)
        code(self.currency)
        bounded_int(self.units, "nonnegative fixed quantity", 1, MAX_QUANTITY)


@dataclass(frozen=True, slots=True)
class Mark:
    symbol: str
    currency: str
    event_at: str
    observed_at: str
    minor_per_unit: int

    def __post_init__(self):
        symbol(self.symbol)
        code(self.currency)
        if age(self.observed_at, self.event_at) < 0:
            raise ValueError("mark from future market clock")
        bounded_int(self.minor_per_unit, "local mark", 1)


@dataclass(frozen=True, slots=True)
class Rate:
    from_currency: str
    to_currency: str
    event_at: str
    observed_at: str
    numerator: int
    denominator: int

    def __post_init__(self):
        if code(self.from_currency) == code(self.to_currency):
            raise ValueError("FX rate requires distinct currency codes")
        if age(self.observed_at, self.event_at) < 0:
            raise ValueError("FX from future market clock")
        ratio(self.numerator, self.denominator)

    @property
    def rate(self):
        return ratio(self.numerator, self.denominator)


@dataclass(frozen=True, slots=True)
class Multiplier:
    currency: str
    numerator: int
    denominator: int

    def __post_init__(self):
        code(self.currency)
        ratio(self.numerator, self.denominator)

    @property
    def factor(self):
        return ratio(self.numerator, self.denominator)


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    local_price: tuple[Multiplier, ...]
    fx: tuple[Multiplier, ...]

    def __post_init__(self):
        symbol(self.name)
        for values in (self.local_price, self.fx):
            if (type(values) is not tuple or len(values) > MAX_CURRENCIES
                    or any(type(v) is not Multiplier for v in values)
                    or len({v.currency for v in values}) != len(values)):
                raise ValueError("invalid duplicate/bounded scenario multiplier list")


@dataclass(frozen=True, slots=True)
class Fixture:
    base_currency: str
    anchor_currency: str
    currencies: tuple[Currency, ...]
    cash: tuple[Cash, ...]
    positions: tuple[Position, ...]
    marks: tuple[Mark, ...]
    rates: tuple[Rate, ...]
    opening_at: str
    closing_at: str
    max_mark_age_seconds: int
    max_fx_age_seconds: int
    scenarios: tuple[Scenario, ...]

    def __post_init__(self):
        code(self.base_currency)
        code(self.anchor_currency)
        if age(self.closing_at, self.opening_at) <= 0:
            raise ValueError("closing clock must follow opening")
        bounded_int(self.max_mark_age_seconds, "mark maximum age", 1, 31*86400)
        bounded_int(self.max_fx_age_seconds, "FX maximum age", 1, 31*86400)
        groups = ((self.currencies, Currency, MAX_CURRENCIES), (self.cash, Cash, MAX_CURRENCIES),
                  (self.positions, Position, MAX_POSITIONS), (self.marks, Mark, MAX_RECORDS),
                  (self.rates, Rate, MAX_RECORDS), (self.scenarios, Scenario, MAX_SCENARIOS))
        for values, cls, maximum in groups:
            if type(values) is not tuple or len(values) > maximum or any(type(v) is not cls for v in values):
                raise ValueError("invalid bounded typed fixture")
        known = {v.code for v in self.currencies}
        if len(known) != len(self.currencies) or not 2 <= len(known) <= MAX_CURRENCIES:
            raise ValueError("unique currency metadata required")
        if self.base_currency not in known or self.anchor_currency not in known or self.base_currency == self.anchor_currency:
            raise ValueError("base and distinct anchor must be declared")
        if len({v.currency for v in self.cash}) != len(self.cash):
            raise ValueError("duplicate currency cash balance")
        instruments = {v.symbol:v.currency for v in self.positions}
        if len(instruments) != len(self.positions):
            raise ValueError("duplicate holding symbol")
        if not self.positions and not any(v.minor for v in self.cash):
            raise ValueError("nonempty long-only basket required")
        if any(v.currency not in known for v in (*self.cash, *self.positions)):
            raise ValueError("unsupported holding currency")
        if any(instruments.get(v.symbol) != v.currency for v in self.marks):
            raise ValueError("unknown instrument or mark currency mismatch")
        if any(v.from_currency not in known or v.to_currency not in known for v in self.rates):
            raise ValueError("unsupported FX currency")
        if len({v.name for v in self.scenarios}) != len(self.scenarios):
            raise ValueError("duplicate scenario name")
        if any(v.currency not in known for s in self.scenarios for v in (*s.local_price, *s.fx)):
            raise ValueError("unknown scenario currency")
        if any(v.currency == self.base_currency for s in self.scenarios for v in s.fx):
            raise ValueError("base currency identity FX cannot be shocked")
        # Within each stream both clocks strictly increase. This version is
        # intentionally not a publication-vintage/correction reconstruction.
        prev_marks = {}
        for mark in self.marks:
            previous = prev_marks.get(mark.symbol)
            if previous is not None and (mark.event_at <= previous.event_at or mark.observed_at <= previous.observed_at):
                raise ValueError("non-increasing mark stream")
            prev_marks[mark.symbol] = mark
        prev_rates = {}
        for rate in self.rates:
            key = tuple(sorted((rate.from_currency, rate.to_currency)))
            previous = prev_rates.get(key)
            if previous is not None and (rate.from_currency != previous.from_currency
                    or rate.to_currency != previous.to_currency or rate.event_at <= previous.event_at
                    or rate.observed_at <= previous.observed_at):
                raise ValueError("non-increasing FX stream or inconsistent orientation")
            prev_rates[key] = rate

    def document(self):
        data = asdict(self)
        # asdict preserves tuples; canonical JSON emits arrays; normalized
        # JSON round-trip makes the document directly parseable.
        return {"schema":"quantai.multicurrency.fixture.v1", "mode":"offline-valuation",
                **json.loads(canonical(data))}


def parse_fixture(value):
    expected = set(Fixture.__dataclass_fields__) | {"schema", "mode"}
    fields(value, expected)
    if value["schema"] != "quantai.multicurrency.fixture.v1" or value["mode"] != "offline-valuation":
        raise ValueError("only offline valuation fixture mode is supported")
    lists = {"currencies":(Currency, MAX_CURRENCIES), "cash":(Cash, MAX_CURRENCIES),
             "positions":(Position, MAX_POSITIONS), "marks":(Mark, MAX_RECORDS),
             "rates":(Rate, MAX_RECORDS)}
    args = {k:value[k] for k in expected-set(lists)-{"schema", "mode", "scenarios"}}
    for name, (cls, limit) in lists.items():
        args[name] = tuple(cls(**fields(v, cls.__dataclass_fields__)) for v in array(value[name], limit))
    scenarios = []
    for scenario in array(value["scenarios"], MAX_SCENARIOS):
        fields(scenario, Scenario.__dataclass_fields__)
        multipliers = [tuple(Multiplier(**fields(v, Multiplier.__dataclass_fields__))
                             for v in array(scenario[name], MAX_CURRENCIES)) for name in ("local_price", "fx")]
        scenarios.append(Scenario(scenario["name"], *multipliers))
    return Fixture(**args, scenarios=tuple(scenarios))
