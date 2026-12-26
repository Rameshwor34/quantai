"""Neutral private portfolio tables normalized to exact native single-snapshot intake."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from quantai.multicurrency import intake
from quantai.multicurrency.model import MAX_CURRENCIES, MAX_POSITIONS, canonical, fields, strict_json
from quantai.research import external_strategy_validation as local

SCHEMA = "quantai-private-portfolio-table-adapter-v1"
RESULT = "quantai-private-portfolio-table-adapter-receipt-v1"
MAX_CONFIG = 8192
MAX_TABLE = 128 * 1024
MAX_INPUTS = 512 * 1024
SHA = re.compile(r"[0-9a-f]{64}\Z")
INT = re.compile(r"(?:0|[1-9][0-9]{0,7})\Z")
HEADERS = {
    "currencies": ("code", "minor_digits"),
    "cash": ("currency", "amount_major"),
    "holdings": ("instrument", "currency", "quantity_units", "units_per_lot", "quote_basis"),
    "marks": ("instrument", "status", "currency", "price_major", "price_basis", "event_at", "observed_at"),
    "fx": ("from_currency", "to_currency", "to_major_per_from_major", "event_at", "observed_at"),
}
MAX_ROWS = {"currencies": MAX_CURRENCIES, "cash": MAX_CURRENCIES, "holdings": MAX_POSITIONS,
            "marks": MAX_POSITIONS, "fx": intake.MAX_FX_QUOTES}
NATIVE_HEADER = ("base_currency", "anchor_currency", "valuation_at", "holdings_at",
                 "max_mark_age_seconds", "max_fx_age_seconds")
DECLARATIONS = {"schema": SCHEMA, "source_authorization": "user_owned_or_authorized",
                "snapshot_basis": "all_cash_and_holdings_declared_fixed_long_only_no_liabilities",
                "mark_basis": "one_explicit_present_or_absent_mark_per_holding",
                "fx_basis": "supplied_directional_quotes_only_missing_paths_unavailable",
                "amount_basis": "declared_major_currency_and_exact_underlying_units"}


@dataclass(frozen=True, slots=True)
class Adapted:
    normalized: bytes
    receipt: dict


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def _pin(blob: bytes, expected: str, maximum: int) -> None:
    _require(type(blob) is bytes and 0 < len(blob) <= maximum, "input outside byte bound")
    _require(type(expected) is str and SHA.fullmatch(expected) is not None
             and hashlib.sha256(blob).hexdigest() == expected, "independent source digest mismatch")


def _json(blob: bytes) -> dict:
    try:
        blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("strict ASCII JSON required") from exc
    value = strict_json(blob)
    _require(type(value) is dict, "JSON object required")
    return value


def _config(blob: bytes) -> dict:
    obj = fields(_json(blob), set(DECLARATIONS) | set(NATIVE_HEADER))
    _require(all(obj[k] == v for k, v in DECLARATIONS.items()), "required authorization and scope declarations absent")
    return {**{k: obj[k] for k in NATIVE_HEADER},
            "schema": intake.INPUT_SCHEMA, "mode": intake.MODE, "holding_basis": intake.SCOPE}


def _table(blob: bytes, name: str) -> list[dict]:
    try:
        text = blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("ASCII CSV required") from exc
    if "\r" in text:
        stripped = text.replace("\r\n", "")
        _require("\r" not in stripped and "\n" not in stripped, "mixed CSV line endings")
        text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    header = HEADERS[name]
    _require(lines and lines[0] == ",".join(header) and len(lines)-1 <= MAX_ROWS[name],
             "unexpected CSV header or row count")
    result = []
    for line in lines[1:]:
        values = line.split(",")
        _require(len(values) == len(header) and all(v == v.strip() and '"' not in v for v in values),
                 "invalid restricted CSV row")
        result.append(dict(zip(header, values, strict=True)))
    return result


def _index(rows: list[dict], key: str) -> dict:
    result = {}
    for row in rows:
        item = row[key]
        _require(type(item) is str and item and item not in result, "duplicate or empty identity")
        result[item] = row
    return result


def _from_tables(tables: dict[str, bytes], header: dict) -> dict:
    all_rows = {key: _table(blob, key) for key, blob in tables.items()}
    currencies = all_rows["currencies"]
    for row in currencies:
        digits = row["minor_digits"]
        _require(INT.fullmatch(digits) is not None, "canonical currency digit integer required")
        row["minor_digits"] = int(digits)
    positions = _index(all_rows["holdings"], "instrument")
    marks = _index(all_rows["marks"], "instrument")
    _require(set(marks) == set(positions), "one explicit mark status row required per holding")
    for symbol, pos in positions.items():
        mark = dict(marks[symbol])
        del mark["instrument"]
        status = mark.pop("status")
        if status == "absent":
            _require(all(v == "" for v in mark.values()), "absent mark must not carry quote values")
            pos["mark"] = None
        else:
            _require(status == "present" and all(v != "" for v in mark.values()), "present mark requires complete fields")
            pos["mark"] = mark
    return {**header, "currencies": currencies, "cash": all_rows["cash"],
            "positions": list(positions.values()), "fx_quotes": all_rows["fx"]}


def _normalize(doc: dict, header: dict) -> bytes:
    fields(doc, set(header) | {"currencies", "cash", "positions", "fx_quotes"})
    _require(all(doc[k] == v and type(doc[k]) is type(v) for k, v in header.items()),
             "native JSON conflicts with explicit configuration")
    # Validate before sorting or comparing IDs to prevent type coercion.
    intake.admit_intake(canonical(doc)+b"\n")
    currencies = _index(doc["currencies"], "code")
    cash = _index(doc["cash"], "currency")
    _require(set(currencies) == set(cash), "explicit cash row required for every prescribed currency including zero")
    # Sorting is deterministic by declared stable identities; source hashes still
    # distinguish supplied row orders. Nothing synthesized except native shape.
    normalized = {**doc, "currencies": sorted(doc["currencies"], key=lambda r: r["code"]),
                  "cash": sorted(doc["cash"], key=lambda r: r["currency"]),
                  "positions": sorted(doc["positions"], key=lambda r: r["instrument"]),
                  "fx_quotes": sorted(doc["fx_quotes"], key=lambda r: (r["from_currency"], r["to_currency"]))}
    result = canonical(normalized)+b"\n"
    _require(len(result) <= intake.MAX_BYTES, "normalized input outside native bound")
    return result


def adapt(inputs: dict[str, bytes], config: bytes, *, source_format: str,
          expected_input_sha256: dict[str, str], expected_config_sha256: str) -> Adapted:
    """Explicit local CSV tables or matching native JSON; no valuation reimplementation."""
    _pin(config, expected_config_sha256, MAX_CONFIG)
    _require(source_format in ("csv_tables", "native_json"), "explicit supported source format required")
    keys = set(HEADERS) if source_format == "csv_tables" else {"native_json"}
    _require(type(inputs) is dict and type(expected_input_sha256) is dict
             and set(inputs) == set(expected_input_sha256) == keys, "exact independently pinned input set required")
    for name in sorted(keys):
        _pin(inputs[name], expected_input_sha256[name], MAX_TABLE if source_format == "csv_tables" else intake.MAX_BYTES)
    _require(sum(len(v) for v in inputs.values()) <= MAX_INPUTS, "aggregate input byte limit")
    header = _config(config)
    if source_format == "csv_tables":
        doc = _from_tables(inputs, header)
    else:
        # Original shape must already be valid (including original strict UTF-8
        # and native bounds); rights and exact metadata still come from config.
        intake.admit_intake(inputs["native_json"])
        doc = _json(inputs["native_json"])
    normalized = _normalize(doc, header)
    native = intake.validate_portfolio(normalized)
    complete = native["complete_portfolio"]["nav_complete"]
    native_bytes = intake.receipt_bytes(normalized)
    body = {"schema": RESULT, "scope": "private_offline_fixed_basket_adapter_only",
            "format": source_format,
            "inputs": {name: {"sha256": expected_input_sha256[name], "bytes": len(inputs[name])}
                       for name in sorted(keys)},
            "config": {"sha256": expected_config_sha256, "bytes": len(config)},
            "normalized": {"sha256": hashlib.sha256(normalized).hexdigest(), "bytes": len(normalized)},
            "native_receipt_sha256": hashlib.sha256(native_bytes).hexdigest(),
            "status": "complete_native_valuation" if complete else "withheld_incomplete_valuation",
            "coverage": native["coverage"], "complete_portfolio": native["complete_portfolio"],
            "native_aggregate": native if complete else None,
            "limitations": [
                "user_declared_rights_currency_precision_snapshot_and_quote_clocks_not_authenticated",
                "neutral_table_or_native_schema_only_no_raw_broker_export_compatibility",
                "all_declared_cash_currencies_and_mark_statuses_explicit_no_inferred_amounts",
                "only_supplied_native_direct_reciprocal_or_declared_anchor_fx_paths_no_new_quotes",
                "incomplete_native_nav_withholds_all_financial_aggregate_values_in_adapter_receipt",
                "normalized_source_and_complete_aggregate_are_private_no_redistribution",
                "no_live_data_trade_performance_or_financial_recommendation",
            ]}
    body["body_sha256"] = hashlib.sha256(local.canonical_json(body)).hexdigest()
    return Adapted(normalized, body)


def receipt_bytes(result: Adapted) -> bytes:
    return local.canonical_json(result.receipt)+b"\n"


def verify_receipt(receipt: bytes, inputs: dict[str, bytes], config: bytes, *,
                   expected_receipt_sha256: str, source_format: str,
                   expected_input_sha256: dict[str, str], expected_config_sha256: str) -> dict:
    _pin(receipt, expected_receipt_sha256, 65536)
    computed = adapt(inputs, config, source_format=source_format, expected_input_sha256=expected_input_sha256,
                     expected_config_sha256=expected_config_sha256)
    _require(receipt == receipt_bytes(computed), "receipt recomputation mismatch")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_native_descriptive_recomputation"}
