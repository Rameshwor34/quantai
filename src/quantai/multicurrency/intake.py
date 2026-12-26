"""Private human-readable intake for the native exact fixed-basket valuation engine.

No data or orders leave the process. Currency metadata and clocks are user declarations,
not verified market data. Fractional quantities are admitted only as exact integer lots
with exact local minor-unit marks. No rounding, borrowing, shorting, or performance claims.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import timedelta
from fractions import Fraction

from .model import (
    MAX_CURRENCIES,
    MAX_MINOR,
    MAX_POSITIONS,
    MAX_QUANTITY,
    MAX_RATIO,
    Cash,
    Currency,
    Fixture,
    Mark,
    Position,
    Rate,
    age,
    array,
    bounded_int,
    canonical,
    clock,
    fields,
    rational,
    sha,
    strict_json,
)
from .valuation import value_basket

INPUT_SCHEMA = "quantai-private-portfolio-intake-v1"
RECEIPT_SCHEMA = "quantai-private-portfolio-valuation-v1"
MODE = "offline-valuation"
SCOPE = "fixed_long_only_no_liabilities"
MAX_BYTES = 512 * 1024
MAX_FX_QUOTES = MAX_CURRENCIES * (MAX_CURRENCIES - 1) // 2
DECIMAL_TEXT = re.compile(r"-?(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,12})?\Z")
PRICE_BASES = ("major_per_unit", "major_per_lot")


@dataclass(frozen=True, slots=True)
class Intake:
    fixture: Fixture
    stale_mark_counts: tuple[tuple[str, int], ...]
    absent_mark_counts: tuple[tuple[str, int], ...]
    stale_fx_quote_count: int


def _decimal(value: object, *, positive: bool) -> Fraction:
    if type(value) is not str or not DECIMAL_TEXT.fullmatch(value):
        raise ValueError("amounts must be bounded plain decimal strings")
    exact = Fraction(value)
    if exact < 0 or (positive and exact == 0):
        raise ValueError("negative, zero or leverage amount outside admitted domain")
    return exact


def _integer(exact: Fraction, *, label: str, low: int, high: int) -> int:
    if exact.denominator != 1:
        raise ValueError(f"{label} not exactly representable; rounding forbidden")
    return bounded_int(exact.numerator, label, low, high)


def _clock(value: str):
    result = clock(value)
    if not 1900 <= result.year <= 2199:
        raise ValueError("UTC timestamp outside admitted range")
    return result


def _observed_age(at: str, event: str, observed: str) -> int:
    _clock(event)
    _clock(observed)
    if age(observed, event) < 0 or age(at, observed) < 0:
        raise ValueError("quote clocks contradict the declared as-of instant")
    return age(at, event)


def _price_basis(value: object) -> str:
    if type(value) is not str or value not in PRICE_BASES:
        raise ValueError("explicit supported quote basis required")
    return value


def _known_currency(value: object, known: dict[str, int]) -> str:
    if type(value) is not str or value not in known:
        raise ValueError("unknown or undeclared currency")
    return value


def admit_intake(blob: bytes) -> Intake:
    """Human-readable JSON is parsed strictly; no inferred code, precision or unit."""
    if type(blob) is not bytes or not 0 < len(blob) <= MAX_BYTES or blob.startswith(b"\xef\xbb\xbf"):
        raise ValueError("invalid bounded intake input bytes")
    try:
        blob.decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("expected UTF-8 JSON") from exc
    value = strict_json(blob)
    fields(value, {
        "schema", "mode", "holding_basis", "base_currency", "anchor_currency", "valuation_at",
        "holdings_at", "max_mark_age_seconds", "max_fx_age_seconds", "currencies",
        "cash", "positions", "fx_quotes",
    })
    if value["schema"] != INPUT_SCHEMA or value["mode"] != MODE or value["holding_basis"] != SCOPE:
        raise ValueError("explicit offline long-only intake declarations required")
    at = value["valuation_at"]
    as_of = _clock(at)
    if _clock(value["holdings_at"]) != as_of:
        raise ValueError("holdings clock must equal valuation clock; no implied unchanged basket")
    mark_max = bounded_int(value["max_mark_age_seconds"], "mark maximum age", 1, 31 * 86400)
    fx_max = bounded_int(value["max_fx_age_seconds"], "FX maximum age", 1, 31 * 86400)
    currencies = tuple(
        Currency(**fields(row, {"code", "minor_digits"}))
        for row in array(value["currencies"], MAX_CURRENCIES, minimum=2)
    )
    known = {currency.code: currency.minor_digits for currency in currencies}
    if len(known) != len(currencies):
        raise ValueError("duplicate currency metadata")
    base = _known_currency(value["base_currency"], known)
    anchor = _known_currency(value["anchor_currency"], known)
    if base == anchor:
        raise ValueError("distinct base and anchor required")
    cash_rows = []
    seen_cash = set()
    for row in array(value["cash"], MAX_CURRENCIES):
        fields(row, {"currency", "amount_major"})
        currency = _known_currency(row["currency"], known)
        if currency in seen_cash:
            raise ValueError("duplicate currency cash balance")
        seen_cash.add(currency)
        amount = _integer(_decimal(row["amount_major"], positive=False) * 10**known[currency],
                          label="cash minor units", low=0, high=MAX_MINOR)
        cash_rows.append(Cash(currency, amount))
    positions, marks = [], []
    seen_symbols = set()
    stale_marks = dict.fromkeys(known, 0)
    absent_marks = dict.fromkeys(known, 0)
    for row in array(value["positions"], MAX_POSITIONS):
        fields(row, {"instrument", "currency", "quantity_units", "units_per_lot", "quote_basis", "mark"})
        currency = _known_currency(row["currency"], known)
        lot_size = _decimal(row["units_per_lot"], positive=True)
        quantity = _decimal(row["quantity_units"], positive=True)
        lots = _integer(quantity / lot_size, label="integer lot count", low=1, high=MAX_QUANTITY)
        basis = _price_basis(row["quote_basis"])
        position = Position(row["instrument"], currency, lots)
        if position.symbol in seen_symbols:
            raise ValueError("duplicate instrument")
        seen_symbols.add(position.symbol)
        positions.append(position)
        mark = row["mark"]
        if mark is None:
            absent_marks[currency] += 1
            continue
        fields(mark, {"currency", "price_major", "price_basis", "event_at", "observed_at"})
        if mark["currency"] != currency or _price_basis(mark["price_basis"]) != basis:
            raise ValueError("mark currency or price basis conflicts with holding declaration")
        major = _decimal(mark["price_major"], positive=True)
        per_lot = major * lot_size if basis == "major_per_unit" else major
        minor_per_lot = _integer(per_lot * 10**known[currency],
                                 label="per-lot local minor mark", low=1, high=MAX_MINOR)
        elapsed = _observed_age(at, mark["event_at"], mark["observed_at"])
        stale_marks[currency] += int(elapsed > mark_max)
        marks.append(Mark(position.symbol, currency, mark["event_at"], mark["observed_at"], minor_per_lot))
    rates, seen_pairs = [], set()
    stale_rates = 0
    for row in array(value["fx_quotes"], MAX_FX_QUOTES):
        fields(row, {"from_currency", "to_currency", "to_major_per_from_major", "event_at", "observed_at"})
        source = _known_currency(row["from_currency"], known)
        target = _known_currency(row["to_currency"], known)
        pair = tuple(sorted((source, target)))
        if source == target or pair in seen_pairs:
            raise ValueError("duplicate, conflicting or same-currency FX quote")
        seen_pairs.add(pair)
        factor = _decimal(row["to_major_per_from_major"], positive=True)
        bounded_int(factor.numerator, "FX reduced numerator", 1, MAX_RATIO)
        bounded_int(factor.denominator, "FX reduced denominator", 1, MAX_RATIO)
        elapsed = _observed_age(at, row["event_at"], row["observed_at"])
        stale_rates += int(elapsed > fx_max)
        rates.append(Rate(source, target, row["event_at"], row["observed_at"],
                          factor.numerator, factor.denominator))

    # Reuse native fixed-basket snapshot contract unchanged. The internal opening
    # placeholder is never evaluated or exported: this intake defines ONE snapshot.
    placeholder = (as_of - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fixture = Fixture(
        base, anchor, currencies, tuple(cash_rows), tuple(positions), tuple(marks), tuple(rates),
        placeholder, at, mark_max, fx_max, (),
    )
    return Intake(fixture, tuple(sorted(stale_marks.items())), tuple(sorted(absent_marks.items())), stale_rates)


def validate_portfolio(blob: bytes) -> dict:
    """Exact aggregate snapshot and concentration, or explicit incompleteness."""
    intake = admit_intake(blob)
    fixture = intake.fixture
    snapshot = value_basket(fixture, fixture.closing_at)
    total = snapshot.nav_minor
    if total is not None and total <= 0:
        raise ArithmeticError("positive admitted basket must have positive complete NAV")
    stale = dict(intake.stale_mark_counts)
    absent = dict(intake.absent_mark_counts)
    exposures = []
    weights = []
    total_cash, foreign_value = Fraction(0), Fraction(0)
    for currency in snapshot.values:
        raw_nav = currency.nav_minor
        if currency.missing_mark_count != stale[currency.code] + absent[currency.code]:
            raise ArithmeticError("native missing-mark count differs from intake accounting")
        if total is not None:
            weight = raw_nav / total
            weights.append(weight)
            if currency.active:
                total_cash += currency.cash_minor * currency.factor
            if currency.code != fixture.base_currency:
                foreign_value += raw_nav
        else:
            weight = None
        alternate = currency.conversion.alternate_rate
        exposures.append({
            "currency": currency.code,
            "minor_digits": currency.minor_digits,
            "active": currency.active,
            "position_count": currency.position_count,
            "absent_mark_count": absent[currency.code],
            "stale_mark_count": stale[currency.code],
            "cash_local_minor": rational(currency.cash_minor),
            "position_local_minor": rational(currency.position_minor),
            "native_currency_nav_base_minor": rational(raw_nav),
            "complete_portfolio_weight": rational(weight),
            "fx_route": currency.conversion.route,
            "fx_uses_reciprocal": any(edge.source_direction == "reciprocal" for edge in currency.conversion.edges),
            "fx_anchor_alternate_disagrees": None if alternate is None else alternate != currency.conversion.rate,
        })
    if weights and sum(weights, Fraction(0)) != 1:
        raise ArithmeticError("exact currency weights must reconcile")
    if total is not None and not 0 <= total_cash <= total:
        raise ArithmeticError("exact cash/position split must reconcile")
    body = {
        "schema": RECEIPT_SCHEMA,
        "scope": "private_descriptive_fixed_basket_only",
        "input": {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()},
        "declarations": {
            "holdings_at": fixture.closing_at,
            "valuation_at": fixture.closing_at,
            "currency_precision": "user_declared_not_iso_verified",
            "holding_basis": SCOPE,
            "base_currency": fixture.base_currency,
            "anchor_currency": fixture.anchor_currency,
            "max_mark_age_seconds": fixture.max_mark_age_seconds,
            "max_fx_age_seconds": fixture.max_fx_age_seconds,
        },
        "coverage": {
            "currency_count": len(fixture.currencies),
            "active_currency_count": sum(v.active for v in snapshot.values),
            "position_count": len(fixture.positions),
            "absent_mark_count": sum(absent.values()),
            "stale_mark_count": sum(stale.values()),
            "fresh_mark_count": len(fixture.positions) - sum(absent.values()) - sum(stale.values()),
            "fx_quote_count": len(fixture.rates),
            "stale_fx_quote_count": intake.stale_fx_quote_count,
            "active_missing_fx_currency_count": sum(v.active and v.factor is None for v in snapshot.values),
        },
        "complete_portfolio": {
            "nav_complete": total is not None,
            "nav_base_minor": rational(total),
            "cash_base_minor": rational(total_cash if total is not None else None),
            "position_base_minor": rational(total - total_cash if total is not None else None),
            "nonbase_currency_value_fraction": rational(foreign_value / total if total is not None else None),
            "currency_value_hhi": rational(sum((w*w for w in weights), Fraction(0)) if total is not None else None),
        },
        "currency_exposures": exposures,
        "limitations": {
            "timing": "User-asserted clocks only; stale/future quotations are not carried forward.",
            "data_rights_and_authenticity": "Externally supplied currency metadata, balances, prices, FX and rights not verified.",
            "incomplete_nav": "Any active missing or stale mark or missing FX path blocks whole-portfolio NAV and all weights.",
            "fx": "Fresh direct or reciprocal rate preferred, otherwise only declared fresh fixed-anchor cross; no arbitrage claim.",
            "concentration": "Currency denomination weights and HHI, not economic FX exposure, VaR or investment risk prediction.",
            "scope": "One fixed-basket mark snapshot; no attribution, flows, leverage, fees, trades, or investment advice.",
            "privacy": "Aggregate-only output can still be financially sensitive; keep receipt local unless deliberately shared.",
        },
    }
    return {**body, "content_sha256": sha(body)}


def receipt_bytes(blob: bytes) -> bytes:
    return canonical(validate_portfolio(blob)) + b"\n"


def verify_against_source(receipt: bytes, source: bytes, *, expected_sha256: str) -> dict:
    if (type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256)
            or hashlib.sha256(receipt).hexdigest() != expected_sha256):
        raise ValueError("independently pinned portfolio receipt digest mismatch")
    if receipt != receipt_bytes(source):
        raise ValueError("portfolio receipt differs from exact recomputation")
    return {"verified": True, "receipt_sha256": expected_sha256,
            "scope": "byte_identity_and_descriptive_fixed_basket_arithmetic"}
