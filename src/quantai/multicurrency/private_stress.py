"""Private fixed-basket stress intake with exact instrument and currency overlays.

Hypothetical deterministic sensitivities. Reuses the native as-of valuation and
currency-only scenario engine. No trading, liquidation, probability or P&L claims.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from fractions import Fraction

from .intake import Intake, admit_intake
from .model import (
    MAX_CURRENCIES,
    MAX_POSITIONS,
    MAX_SCENARIOS,
    Multiplier,
    Scenario,
    array,
    canonical,
    fields,
    rational,
    sha,
    strict_json,
)
from .scenario import scenario_result
from .valuation import value_basket

SCHEMA = "quantai-private-portfolio-stress-v1"
RECEIPT_SCHEMA = "quantai-private-portfolio-stress-receipt-v1"
MAX_SCENARIO_BYTES = 256 * 1024
MAX_RECEIPT_BYTES = 1024 * 1024
SHOCK_TEXT = re.compile(r"-?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,6})?\Z")
MONETARY_FIELDS = (
    "baseline_cash_base_minor",
    "baseline_position_base_minor",
    "baseline_nav_base_minor",
    "stressed_cash_base_minor",
    "stressed_position_base_minor",
    "stressed_nav_base_minor",
    "cash_change_base_minor",
    "position_change_base_minor",
    "currency_price_effect_base_minor",
    "instrument_price_overlay_effect_base_minor",
    "cash_fx_effect_base_minor",
    "opening_position_fx_effect_base_minor",
    "price_fx_interaction_base_minor",
    "total_change_base_minor",
    "reconciliation_residual_base_minor",
)


@dataclass(frozen=True, slots=True)
class Stress:
    scenario_id: int
    local: tuple[tuple[str, Fraction], ...]
    instrument: tuple[tuple[str, Fraction], ...]
    fx: tuple[tuple[str, Fraction], ...]


def _multiplier(value: object) -> Fraction:
    if type(value) is not str or not SHOCK_TEXT.fullmatch(value):
        raise ValueError("shock must be bounded plain decimal percent text")
    pct = Fraction(value)
    if not -100 < pct <= 500:
        raise ValueError("shock outside strictly positive multiplier domain")
    return 1 + pct / 100


def _axis(value: object, key: str, allowed: set[str], limit: int) -> tuple[tuple[str, Fraction], ...]:
    observed = {}
    for row in array(value, limit):
        fields(row, {key, "percent"})
        identifier = row[key]
        if type(identifier) is not str or identifier not in allowed or identifier in observed:
            raise ValueError("unknown, inactive or duplicate shock key")
        observed[identifier] = _multiplier(row["percent"])
    return tuple(sorted(observed.items()))


def admit_scenarios(blob: bytes, intake: Intake) -> tuple[Stress, ...]:
    if type(blob) is not bytes or not 0 < len(blob) <= MAX_SCENARIO_BYTES or blob.startswith(b"\xef\xbb\xbf"):
        raise ValueError("invalid bounded scenario input")
    try:
        blob.decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("invalid UTF-8 scenario JSON") from exc
    spec = strict_json(blob)
    fields(spec, {"schema", "mode", "base_currency", "shock_units", "fx_direction",
                  "unlisted_shocks", "local_overlay", "scenarios"})
    expected = {
        "schema": SCHEMA,
        "mode": "hypothetical-fixed-basket-stress",
        "base_currency": intake.fixture.base_currency,
        "shock_units": "percentage_of_reference",
        "fx_direction": "base_major_per_local_major",
        "unlisted_shocks": "zero_percent",
        "local_overlay": "multiplicative_currency_then_instrument",
    }
    if any(spec[k] != v for k, v in expected.items()):
        raise ValueError("explicit compatible scenario declarations required")
    position_currencies = {position.currency for position in intake.fixture.positions}
    instruments = {position.symbol for position in intake.fixture.positions}
    active_fx = (position_currencies | {cash.currency for cash in intake.fixture.cash if cash.minor > 0})
    active_fx.discard(intake.fixture.base_currency)
    admitted = []
    for i, scenario in enumerate(array(spec["scenarios"], MAX_SCENARIOS, minimum=1), start=1):
        fields(scenario, {"scenario_id", "currency_price_shocks", "instrument_price_shocks", "fx_shocks"})
        if type(scenario["scenario_id"]) is not int or scenario["scenario_id"] != i:
            raise ValueError("scenario IDs must be consecutive integers starting at one")
        admitted.append(Stress(i,
                               _axis(scenario["currency_price_shocks"], "currency",
                                     position_currencies, MAX_CURRENCIES),
                               _axis(scenario["instrument_price_shocks"], "instrument",
                                     instruments, MAX_POSITIONS),
                               _axis(scenario["fx_shocks"], "currency", active_fx, MAX_CURRENCIES)))
    return tuple(admitted)


def _rational_to_fraction(value: dict) -> Fraction:
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def _native_multiplier_rows(pairs: tuple[tuple[str, Fraction], ...]) -> tuple[Multiplier, ...]:
    return tuple(Multiplier(currency, factor.numerator, factor.denominator) for currency, factor in pairs)


def _exact_parts(cash: int, position: int, price_only: Fraction,
                 price_after_overlay: Fraction, factor: Fraction, fx: Fraction) -> dict[str, Fraction]:
    """Separate exact local price, cash FX, initial-position FX and interaction."""
    c0, p0 = cash*factor, position*factor
    c1, p1 = cash*factor*fx, price_after_overlay*factor*fx
    currency_price = (price_only-position)*factor
    overlay = (price_after_overlay-price_only)*factor
    cash_fx = cash*factor*(fx-1)
    position_fx = position*factor*(fx-1)
    interaction = (price_after_overlay-position)*factor*(fx-1)
    total_delta = c1+p1-c0-p0
    residual = total_delta-currency_price-overlay-cash_fx-position_fx-interaction
    if residual or c1-c0 != cash_fx or p1-p0 != currency_price+overlay+position_fx+interaction:
        raise ArithmeticError("exact stress decomposition did not reconcile")
    return dict(zip(MONETARY_FIELDS, (
        c0, p0, c0+p0, c1, p1, c1+p1, c1-c0, p1-p0, currency_price, overlay, cash_fx,
        position_fx, interaction, total_delta, residual,
    ), strict=True))


def _null_amounts() -> dict:
    return dict.fromkeys(MONETARY_FIELDS)


def _scenario(intake: Intake, snapshot, stress: Stress) -> dict:
    fixture = intake.fixture
    base_total = snapshot.nav_minor
    complete = base_total is not None
    local, instruments, fx = dict(stress.local), dict(stress.instrument), dict(stress.fx)
    # Preserve the native currency-only arithmetic. Instrument overlay is a new
    # layer; independently compare its currency-only predecessor to the native result.
    native_rows = {}
    native_total = None
    if complete:
        native_case = Scenario(f"PRIVATE-{stress.scenario_id:02d}",
                               _native_multiplier_rows(stress.local), _native_multiplier_rows(stress.fx))
        native_fixture = replace(fixture, scenarios=(native_case,))
        native = scenario_result(native_fixture, native_case)
        if not native["complete"]:
            raise ArithmeticError("native scenario unexpectedly incomplete")
        native_rows = {row["currency"]: _rational_to_fraction(row["stressed_nav_base_minor"])
                       for row in native["currencies"]}
        native_total = _rational_to_fraction(native["stressed_nav_base_minor"])
    marks = {mark.symbol: mark for mark in fixture.marks}
    aggregate: dict[str, Fraction] = dict.fromkeys(MONETARY_FIELDS, Fraction(0))
    overlay_with_fx = Fraction(0)
    currency_rows = []
    for row in snapshot.values:
        currency = row.code
        positions = tuple(position for position in fixture.positions if position.currency == currency)
        local_factor = local.get(currency, Fraction(1))
        fx_factor = fx.get(currency, Fraction(1))
        count_shocked = sum(position.symbol in instruments for position in positions)
        info = {
            "currency": currency,
            "active": row.active,
            "currency_price_multiplier": rational(local_factor),
            "fx_conversion_multiplier": rational(fx_factor),
            "instrument_overlay_count": count_shocked,
        }
        if not complete:
            currency_rows.append({**info, **_null_amounts()})
            continue
        if not row.active:
            parts = dict.fromkeys(MONETARY_FIELDS, Fraction(0))
            if native_rows[currency] != 0:
                raise ArithmeticError("inactive native currency unexpectedly valued")
        else:
            if row.position_minor is None or row.factor is None:
                raise ArithmeticError("complete native snapshot missing active currency arithmetic")
            positions_native = {p.symbol: p.units*marks[p.symbol].minor_per_unit for p in positions}
            if sum(positions_native.values()) != row.position_minor:
                raise ArithmeticError("instrument totals do not reconcile with native currency value")
            p_currency = row.position_minor*local_factor
            p_overlay = local_factor*sum(
                (value*instruments.get(symbol, Fraction(1)) for symbol, value in positions_native.items()),
                Fraction(0),
            )
            predecessor = (row.cash_minor+p_currency)*row.factor*fx_factor
            if predecessor != native_rows[currency]:
                raise ArithmeticError("native currency-only scenario mismatch")
            parts = _exact_parts(row.cash_minor, row.position_minor, p_currency, p_overlay, row.factor, fx_factor)
            overlay_delta = parts["stressed_nav_base_minor"]-predecessor
            if overlay_delta != (p_overlay-p_currency)*row.factor*fx_factor:
                raise ArithmeticError("instrument overlay and FX cross mismatch")
            overlay_with_fx += overlay_delta
        for key, value in parts.items():
            aggregate[key] += value
        currency_rows.append({**info, **{k:rational(v) for k,v in parts.items()}})
    if complete:
        if (aggregate["baseline_nav_base_minor"] != base_total
                or aggregate["stressed_nav_base_minor"] != native_total+overlay_with_fx
                or aggregate["reconciliation_residual_base_minor"] != 0
                or aggregate["stressed_nav_base_minor"] <= 0):
            raise ArithmeticError("whole portfolio stress reconciliation failed")
        exported = {k:rational(v) for k,v in aggregate.items()}
        change_fraction = rational(aggregate["total_change_base_minor"]/base_total)
    else:
        exported = _null_amounts()
        change_fraction = None
    return {
        "scenario_id": stress.scenario_id,
        "complete": complete,
        "status": "exact_hypothetical_sensitivity" if complete else "withheld_incomplete_baseline",
        "currency_price_shock_count": len(stress.local),
        "instrument_price_shock_count": len(stress.instrument),
        "fx_shock_count": len(stress.fx),
        "native_currency_only_reconciled": complete,
        "total_change_fraction_of_baseline_nav": change_fraction,
        **exported,
        "currency_contributions": currency_rows,
    }


def validate_stress(portfolio_blob: bytes, scenario_blob: bytes) -> dict:
    intake = admit_intake(portfolio_blob)
    scenarios = admit_scenarios(scenario_blob, intake)
    fixture = intake.fixture
    snapshot = value_basket(fixture, fixture.closing_at)
    total = snapshot.nav_minor
    if total is not None and total <= 0:
        raise ArithmeticError("positive complete baseline required")
    missing_marks = sum(v for _, v in intake.absent_mark_counts)
    stale_marks = sum(v for _, v in intake.stale_mark_counts)
    if sum(row.missing_mark_count for row in snapshot.values) != missing_marks+stale_marks:
        raise ArithmeticError("baseline missing-mark accounting mismatch")
    body = {
        "schema": RECEIPT_SCHEMA,
        "scope": "private_hypothetical_fixed_basket_sensitivity_only",
        "inputs": {
            "portfolio": {"bytes": len(portfolio_blob), "sha256": hashlib.sha256(portfolio_blob).hexdigest()},
            "scenarios": {"bytes": len(scenario_blob), "sha256": hashlib.sha256(scenario_blob).hexdigest()},
        },
        "baseline": {
            "valuation_at": fixture.closing_at,
            "base_currency": fixture.base_currency,
            "base_minor_digits": next(c.minor_digits for c in fixture.currencies if c.code == fixture.base_currency),
            "nav_complete": total is not None,
            "nav_base_minor": rational(total),
            "position_count": len(fixture.positions),
            "active_currency_count": sum(row.active for row in snapshot.values),
            "absent_mark_count": missing_marks,
            "stale_mark_count": stale_marks,
            "stale_fx_quote_count": intake.stale_fx_quote_count,
            "active_missing_fx_currency_count": sum(row.active and row.factor is None for row in snapshot.values),
        },
        "scenario_declarations": {
            "shock_units": "percentage_of_reference",
            "fx_direction": "base_major_per_local_major",
            "local_overlay": "multiplicative_currency_then_instrument",
            "unlisted_shocks": "zero_percent",
        },
        "scenarios": [_scenario(intake, snapshot, stress) for stress in scenarios],
        "limitations": {
            "shock_scope": "Stipulated shocks to local marked positions and resolved base conversion rates, not calibrated probability or market forecast.",
            "overlay": "Currency price multiplier applies first, then individual instrument overlay including their local product.",
            "fx": "FX shock multiplies base major per local major on both cash and positions; existing routes not reselected.",
            "completeness": "Any missing or stale active mark or missing FX path blocks all scenario monetary amounts, including unaffected currencies.",
            "price": "Positive hypothetical prices and FX only; no liquidation proceeds, borrowing, margin, realized P&L or trade instruction.",
            "privacy": "No raw instrument or holding rows exported. Aggregated financial amounts may still be sensitive.",
            "provenance": "User-asserted holdings, marks, clocks, currency metadata, rights and scenario parameters not independently authenticated.",
        },
    }
    return {**body, "content_sha256": sha(body)}


def receipt_bytes(portfolio_blob: bytes, scenario_blob: bytes) -> bytes:
    raw = canonical(validate_stress(portfolio_blob, scenario_blob)) + b"\n"
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("stress receipt exceeds output bound")
    return raw


def verify_against_sources(receipt: bytes, portfolio: bytes, scenarios: bytes, *,
                           expected_receipt_sha256: str, expected_portfolio_sha256: str,
                           expected_scenarios_sha256: str) -> dict:
    for raw, pin in ((receipt, expected_receipt_sha256), (portfolio, expected_portfolio_sha256),
                     (scenarios, expected_scenarios_sha256)):
        if type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin) or hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("independently pinned stress input/receipt digest mismatch")
    if receipt != receipt_bytes(portfolio, scenarios):
        raise ValueError("stress receipt differs from exact source recomputation")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_exact_hypothetical_fixed_basket_arithmetic"}
