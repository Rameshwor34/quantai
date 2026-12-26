"""Private, bounded reconciliation of a declared complete local spot fill ledger."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from fractions import Fraction

from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-executed-fill-ledger-v1"
RECEIPT = "quantai-executed-fill-reconciliation-v1"
MAX_SOURCE_BYTES = 1024 * 1024
MAX_FILLS = 4096
MAX_INSTRUMENTS = 256
SHA = re.compile(r"[0-9a-f]{64}\Z")
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,12})?\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\Z")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{6})?Z\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")
DECLARATIONS = {
    "source_authorization": "user_owned_or_authorized",
    "instrument_type": "unleveraged_spot_units",
    "price_units": "account_currency_per_instrument_unit",
    "quantity_units": "signed_instrument_units",
    "fee_units": "account_currency_nonnegative",
    "cash_flow_scope": "fills_and_fees_only_no_other_movements",
    "inventory_scope": "fills_only_no_corporate_actions_or_transfers",
    "execution_scope": "actual_reported_executions_not_orders",
    "sequence_scope": "contiguous_declared_ledger_order",
    "snapshot_scope": "opening_before_first_and_closing_after_last_fill",
    "balance_policy": "nonnegative_cash_and_inventory_after_every_fill",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _keys(value: object, keys: set[str]) -> dict:
    _require(type(value) is dict and set(value) == keys, "unexpected exact object schema")
    return value


def _object(pairs: list[tuple[str, object]]) -> dict:
    out = {}
    for key, value in pairs:
        _require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def _bad(_: str) -> None:
    raise ValueError("unsupported JSON nonfinite constant")


def _decimal(value: object) -> Fraction:
    _require(type(value) is str and DECIMAL.fullmatch(value) is not None,
             "expected exact bounded decimal string")
    result = Fraction(value)
    _require(not (result == 0 and value.startswith("-")), "negative zero prohibited")
    return result


def _stamp(value: object) -> datetime:
    _require(type(value) is str and TIMESTAMP.fullmatch(value) is not None,
             "explicit UTC timestamp required")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid UTC timestamp") from exc


def _identity(value: object) -> str:
    _require(type(value) is str and IDENTIFIER.fullmatch(value) is not None,
             "invalid bounded identifier")
    return value


def _exact(value: Fraction) -> str:
    return str(value)


def _snapshot(value: object, instruments: set[str]) -> tuple[datetime, Fraction, dict[str, Fraction]]:
    row = _keys(value, {"timestamp", "cash", "inventory"})
    cash = _decimal(row["cash"])
    _require(cash >= 0, "negative declared snapshot cash")
    quantities = row["inventory"]
    _require(type(quantities) is dict and set(quantities) == instruments,
             "snapshots must explicitly enumerate all instrument balances")
    inventory = {key: _decimal(amount) for key, amount in quantities.items()}
    _require(all(amount >= 0 for amount in inventory.values()), "negative snapshot inventory")
    return _stamp(row["timestamp"]), cash, inventory


def _load(blob: bytes, expected_source_sha256: str) -> dict:
    _require(type(blob) is bytes and 0 < len(blob) <= MAX_SOURCE_BYTES, "invalid source size")
    _require(type(expected_source_sha256) is str and SHA.fullmatch(expected_source_sha256) is not None
             and hashlib.sha256(blob).hexdigest() == expected_source_sha256,
             "independent source digest mismatch")
    try:
        value = json.loads(blob.decode("ascii"), object_pairs_hook=_object, parse_constant=_bad)
    except (UnicodeDecodeError, RecursionError, ValueError) as exc:
        raise ValueError("invalid bounded strict JSON ledger") from exc
    return _keys(value, {"schema", "declarations", "currency", "instruments", "opening", "closing", "fills"})


def reconcile(blob: bytes, *, expected_source_sha256: str) -> dict:
    """Reconstruct exact balances from source-reported fills; no valuation or trading."""
    source = _load(blob, expected_source_sha256)
    _require(source["schema"] == SCHEMA and source["declarations"] == DECLARATIONS,
             "unsupported schema or required declarations absent")
    currency = source["currency"]
    _require(type(currency) is str and CURRENCY.fullmatch(currency) is not None,
             "explicit single account currency code required")
    instruments = source["instruments"]
    _require(type(instruments) is list and 0 < len(instruments) <= MAX_INSTRUMENTS,
             "invalid instrument universe size")
    universe = {_identity(i) for i in instruments}
    _require(len(universe) == len(instruments), "duplicate instruments")
    opened, opening_cash, inventory = _snapshot(source["opening"], universe)
    closed, closing_cash, closing_inventory = _snapshot(source["closing"], universe)
    _require(opened < closed, "invalid snapshot window")
    fills = source["fills"]
    _require(type(fills) is list and 0 < len(fills) <= MAX_FILLS, "invalid fill count")
    opening_inventory = inventory.copy()
    net_units = dict.fromkeys(universe, Fraction(0))
    cash = opening_cash
    buys = sells = 0
    buy_value = sell_value = fees = Fraction(0)
    fill_ids = set()
    previous = opened
    same_timestamp = 0
    touched = set()
    min_cash = opening_cash
    for sequence, obj in enumerate(fills, start=1):
        row = _keys(obj, {"sequence", "fill_id", "timestamp", "instrument", "currency",
                          "signed_quantity", "price", "fee"})
        _require(type(row["sequence"]) is int and row["sequence"] == sequence,
                 "sequence must be contiguous declared ledger order starting at one")
        fill_id = _identity(row["fill_id"])
        _require(fill_id not in fill_ids, "duplicate execution identifier")
        fill_ids.add(fill_id)
        when = _stamp(row["timestamp"])
        _require(opened < when < closed and when >= previous, "fill outside window or nonchronological")
        same_timestamp += int(when == previous)
        previous = when
        instrument = _identity(row["instrument"])
        _require(instrument in universe and row["currency"] == currency,
                 "unknown instrument or nonaccount fill currency")
        quantity, price, fee = (_decimal(row[key]) for key in ("signed_quantity", "price", "fee"))
        _require(quantity != 0 and price > 0 and fee >= 0, "invalid fill quantity, price or fee")
        notional = quantity * price
        fees += fee
        if quantity > 0:
            buys += 1
            buy_value += notional
        else:
            sells += 1
            sell_value -= notional
        cash -= notional + fee
        inventory[instrument] += quantity
        net_units[instrument] += quantity
        touched.add(instrument)
        min_cash = min(min_cash, cash)
        _require(cash >= 0 and inventory[instrument] >= 0, "negative cash or inventory during replay")
    cash_conservation = cash == opening_cash - buy_value + sell_value - fees
    inventory_conservation = all(inventory[i] == opening_inventory[i] + net_units[i] for i in universe)
    mismatches = sum(inventory[i] != closing_inventory[i] for i in universe)
    cash_delta = cash - closing_cash
    body = {
        "schema": RECEIPT,
        "status": "matched_declared_snapshots" if cash_delta == 0 and mismatches == 0 else "snapshot_mismatch",
        "input": {"sha256": expected_source_sha256, "bytes": len(blob)},
        "scope": "private_offline_exact_arithmetic_only",
        "account_currency": currency,
        "coverage": {"fill_count": len(fills), "buy_count": buys, "sell_count": sells,
                     "same_timestamp_following_count": same_timestamp,
                     "instrument_count": len(universe), "touched_instrument_count": len(touched)},
        "cash": {key: _exact(value) for key, value in {
            "opening": opening_cash, "buy_notional": buy_value, "sell_notional": sell_value,
            "fees": fees, "gross_executed_notional": buy_value + sell_value,
            "computed_closing": cash, "declared_closing": closing_cash,
            "computed_minus_declared_closing": cash_delta, "minimum_replayed_cash": min_cash,
        }.items()},
        "inventory": {"matching_count": len(universe) - mismatches, "mismatch_count": mismatches,
                      "conservation": inventory_conservation},
        "cash_conservation": cash_conservation,
        "arithmetic_units": "canonical_exact_rational_strings_in_account_currency",
        "ordering": "declared_contiguous_sequence_breaks_equal_utc_timestamps",
        "limitations": [
            "source_authorization_and_snapshot_authenticity_user_declared_not_verified",
            "contiguous_export_sequence_does_not_prove_complete_broker_execution_history",
            "no_external_cash_movement_corporate_action_transfer_or_fx_conversion_supported",
            "no_inferred_fill_no_market_price_no_mark_to_market_no_profit_or_performance_claim",
            "no_broker_connector_orders_or_trading_interface",
            "aggregate_receipt_contains_private_financial_information_do_not_publish",
        ],
    }
    body["body_sha256"] = hashlib.sha256(native.canonical_json(body)).hexdigest()
    return body


def receipt_bytes(blob: bytes, *, expected_source_sha256: str) -> bytes:
    return native.canonical_json(reconcile(blob, expected_source_sha256=expected_source_sha256)) + b"\n"


def verify_receipt(receipt: bytes, blob: bytes, *, expected_source_sha256: str,
                   expected_receipt_sha256: str) -> dict:
    _require(type(receipt) is bytes and 0 < len(receipt) <= 32768
             and type(expected_receipt_sha256) is str and SHA.fullmatch(expected_receipt_sha256) is not None
             and hashlib.sha256(receipt).hexdigest() == expected_receipt_sha256, "receipt digest mismatch")
    _require(receipt == receipt_bytes(blob, expected_source_sha256=expected_source_sha256),
             "receipt recomputation mismatch")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_exact_descriptive_recomputation"}
