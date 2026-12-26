"""Local receipt dossier: bounded evidence identity, not independent validation.

Only native aggregate receipts are admitted; raw return rows, paper fixtures,
journals, browser envelopes, and arbitrary JSON are not dossier evidence.
Declared lineage is routed through the pinned commercial source policy, not
verified as actual provenance. The dossier exports no source paths or metrics.
"""
from __future__ import annotations

import hashlib
import math
import re
from datetime import date
from pathlib import Path

from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import MAX_EVENTS, MAX_SAFE_INTEGER, canonical, strict_json
from quantai.paper.replay import MAX_RECEIPT_BYTES
from quantai.paper.replay import SCOPE as PAPER_SCOPE
from quantai.research.commercial_sources import POLICY_SHA256, SOURCE_ID, assess_lineage, load_policy
from quantai.research.external_strategy_validation import (
    COST_BPS,
    MAX_BYTES,
    MAX_ROWS,
    UNKNOWN,
    write_receipt,
)
from quantai.research.external_strategy_validation import SCHEMA as EXTERNAL_SCHEMA

MANIFEST_SCHEMA = "quantai-local-evidence-manifest-v1"
DOSSIER_SCHEMA = "quantai-local-evidence-dossier-v1"
PAPER_SCHEMA = "quantai.paper.receipt.v1"
KINDS = {"external-strategy-receipt": EXTERNAL_SCHEMA, "offline-paper-receipt": PAPER_SCHEMA}
MAX_ITEMS = 5
MAX_MANIFEST_BYTES = 32 * 1024
MAX_DOSSIER_BYTES = 64 * 1024
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
BASENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json\Z")
WINDOWS_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
ROOT_NODE = "dossier-root"
STRATEGY_FIELDS = {"total_return", "annual_mean_return", "annual_volatility", "sharpe_zero_rf", "max_drawdown"}
PAIRED_FIELDS = {"annual_mean_difference", "annual_tracking_error", "information_ratio"}
PAPER_STATES = {"cancelled", "expired", "filled", "open", "partial", "rejected"}
PAPER_INTS = {
    "observations", "distinct_orders", "requested_lots", "filled_lots", "rejected_lots",
    "closed_unfilled_lots", "open_unfilled_lots", "fill_events", "expired_orders",
    "duplicate_commands", "stale_quotes", "risk_blocked_buy_attempts", "cancel_rejections",
    "initial_cash_cents", "ending_cash_cents", "principal_buy_cents", "principal_sell_cents",
    "fees_cents", "reserved_cash_cents", "max_reserved_cash_cents", "held_instrument_count",
    "cash_residual_cents", "max_position_residual_lots",
}
UNKNOWN_DOSSIER = (
    "actual_data_provenance_and_rights",
    "strategy_or_fixture_recomputation",
    "historical_information_availability",
    "statistical_and_prospective_performance",
    "security_review_and_regulatory_eligibility",
)


def _fields(obj, fields: set[str]) -> dict:
    if type(obj) is not dict or set(obj) != fields:
        raise ValueError("unexpected evidence fields")
    return obj


def _integer(value, low: int = 0, high: int = MAX_SAFE_INTEGER) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid bounded evidence integer")
    return value


def _hash(value) -> str:
    if type(value) is not str or not DIGEST.fullmatch(value):
        raise ValueError("independent lowercase SHA-256 required")
    return value


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _name(value) -> str:
    if (type(value) is not str or not BASENAME.fullmatch(value)
            or WINDOWS_DEVICE.fullmatch(value[:-5])):
        raise ValueError("evidence must be a safe JSON basename")
    return value


def _id(value) -> str:
    if type(value) is not str or not SOURCE_ID.fullmatch(value) or value == ROOT_NODE:
        raise ValueError("invalid declared lineage identifier")
    return value


def _checked_json(raw: bytes):
    value = strict_json(raw)
    # Control depth/nodes before canonical serialization or recursive walking.
    stack = [(value, 0)]
    count = 0
    while stack:
        entry, depth = stack.pop()
        count += 1
        if count > 16384 or depth > 16:
            raise ValueError("evidence structure exceeds bound")
        if type(entry) is dict:
            stack.extend((v, depth + 1) for v in entry.values())
        elif type(entry) is list:
            stack.extend((v, depth + 1) for v in entry)
        elif type(entry) is int and abs(entry) > MAX_SAFE_INTEGER:
            raise ValueError("evidence integer exceeds exact bounded domain")
        elif type(entry) is float and not math.isfinite(entry):
            raise ValueError("nonfinite evidence value")
        elif type(entry) is str and len(entry) > 4096:
            raise ValueError("evidence text exceeds bound")
    return value


def _read_pin(path: Path, sha: str, size: int) -> bytes:
    expected = _hash(sha)
    raw = read_bounded(path, size)
    if not raw or _sha(raw) != expected:
        raise ValueError("independently pinned file SHA-256 mismatch")
    return raw


def _verify_frame(raw: bytes, field: str, keys: set[str]) -> tuple[dict, str]:
    obj = _fields(_checked_json(raw), keys | {field})
    internal = _hash(obj[field])
    body = {k: v for k, v in obj.items() if k != field}
    if canonical(obj) + b"\n" != raw or _sha(canonical(body)) != internal:
        raise ValueError("noncanonical receipt or internal digest mismatch")
    return body, internal


def _number(value, *, null: bool = False):
    if null and value is None:
        return
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid evidence metric number")


def _strategy_metrics(value) -> None:
    m = _fields(value, STRATEGY_FIELDS)
    for k, val in m.items():
        _number(val, null=k == "sharpe_zero_rf")
    if m["total_return"] < -1 or m["annual_volatility"] < 0 or not 0 <= m["max_drawdown"] <= 1:
        raise ValueError("external strategy metric domain mismatch")


def _paired_metrics(value) -> None:
    m = _fields(value, PAIRED_FIELDS)
    for k, val in m.items():
        _number(val, null=k == "information_ratio")
    if m["annual_tracking_error"] < 0:
        raise ValueError("negative tracking error")


def _day(value) -> date:
    if type(value) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("invalid coverage date")
    d = date.fromisoformat(value)
    if not 1900 <= d.year <= 2199:
        raise ValueError("coverage date out of range")
    return d


def verify_external(raw: bytes) -> dict:
    """Check native receipt schema, frame and limited summary identities, not CSV arithmetic."""
    body, internal = _verify_frame(raw, "content_sha256", {
        "schema", "scope", "input", "declarations", "coverage", "strategy",
        "benchmark", "paired", "cost_sensitivity", "provenance", "limitations",
    })
    if body["schema"] != EXTERNAL_SCHEMA or body["scope"] != "descriptive_only":
        raise ValueError("not a native descriptive receipt")
    inp = _fields(body["input"], {"sha256", "bytes"})
    _hash(inp["sha256"])
    _integer(inp["bytes"], 1, MAX_BYTES)
    dec = _fields(body["declarations"], {
        "basis", "clock", "return_units", "periods_per_year", "turnover_supplied", "turnover_units",
    })
    if (dec["basis"] not in ("gross", "net") or dec["clock"] not in ("business_daily", "calendar_daily")
            or dec["return_units"] != "daily_simple_fraction" or type(dec["turnover_supplied"]) is not bool):
        raise ValueError("invalid return declarations")
    periods = 252 if dec["clock"] == "business_daily" else 365
    turnover_units = "one_way_notional_fraction_of_start_nav" if dec["turnover_supplied"] else None
    if type(dec["periods_per_year"]) is not int or dec["periods_per_year"] != periods or dec["turnover_units"] != turnover_units:
        raise ValueError("return units or annualization mismatch")
    cov = _fields(body["coverage"], {
        "observations", "first_date", "last_date", "calendar_span_days", "nominal_daily_slots",
        "unobserved_nominal_slots", "coverage_note",
    })
    n = _integer(cov["observations"], 2, MAX_ROWS)
    start, end = _day(cov["first_date"]), _day(cov["last_date"])
    span = (end - start).days + 1
    if not 1 <= span <= 110000:
        raise ValueError("invalid date span")
    if dec["clock"] == "business_daily":
        if start.weekday() >= 5 or end.weekday() >= 5:
            raise ValueError("business coverage endpoint on weekend")
        slots = sum(date.fromordinal(i).weekday() < 5 for i in range(start.toordinal(), end.toordinal() + 1))
    else:
        slots = span
    if (_integer(cov["calendar_span_days"], 1) != span
            or _integer(cov["nominal_daily_slots"], n) != slots
            or _integer(cov["unobserved_nominal_slots"]) != slots - n
            or cov["coverage_note"] != "Nominal slots ignore exchange holidays, closures and unknown omitted observations."):
        raise ValueError("external coverage arithmetic mismatch")
    _strategy_metrics(body["strategy"])
    _strategy_metrics(body["benchmark"])
    _paired_metrics(body["paired"])
    cost = _fields(body["cost_sensitivity"], {"status", "scenarios"})
    expected_status = "withheld_reported_net" if dec["basis"] == "net" else (
        "available" if dec["turnover_supplied"] else "withheld_missing_turnover"
    )
    if cost["status"] != expected_status or type(cost["scenarios"]) is not list:
        raise ValueError("cost status mismatch")
    if expected_status != "available":
        if cost["scenarios"]:
            raise ValueError("withheld cost scenarios must be empty")
    else:
        if len(cost["scenarios"]) != len(COST_BPS):
            raise ValueError("cost scenario count mismatch")
        for bps, scenario in zip(COST_BPS, cost["scenarios"], strict=True):
            s = _fields(scenario, {"cost_bps", "status", "strategy", "paired"})
            if type(s["cost_bps"]) is not int or s["cost_bps"] != bps:
                raise ValueError("cost scenario order mismatch")
            if s["status"] == "ok":
                _strategy_metrics(s["strategy"])
                _paired_metrics(s["paired"])
                if bps == 0 and (s["strategy"] != body["strategy"] or s["paired"] != body["paired"]):
                    raise ValueError("zero-cost summary mismatch")
            elif (bps == 0 or s["status"] not in ("invalid_nonpositive_nav", "invalid_numeric_domain")
                  or s["strategy"] is not None or s["paired"] is not None):
                raise ValueError("invalid cost scenario status")
    if body["provenance"] != {
        "byte_identity": "sha256_of_supplied_bytes",
        "basis_and_clock": "user_declared_unverified",
        "unknown": list(UNKNOWN),
        "independent_validation": "not_established",
    }:
        raise ValueError("external provenance must stay explicitly unknown")
    limitations = _fields(body["limitations"], {"metric_basis", "risk_free_rate", "cost_model", "leakage", "decision"})
    if limitations != {
        "metric_basis": "Observed paired slots only; arithmetic annualization, not CAGR or expected future return.",
        "risk_free_rate": 0,
        "cost_model": "Hypothetical additive fee per start NAV; unchanged benchmark, no spread or market impact.",
        "leakage": "Cannot detect training leakage, selection bias, or actual information availability from returns alone.",
        "decision": "Not financial advice, independent research certification, or permission for any trade.",
    } or type(limitations["risk_free_rate"]) is not int:
        raise ValueError("external receipt limitations mismatch")
    return {
        "internal_sha256": internal,
        "observations_reported": n,
        "evidence_class": "descriptive_returns_receipt",
        "source_recomputed": False,
    }


def verify_paper(raw: bytes) -> dict:
    """Check native paper receipt frame, bounded summary identities, not fixture or journal replay."""
    body, internal = _verify_frame(raw, "receipt_sha256", {
        "schema", "mode", "scope", "fixture_sha256", "summary", "trajectory",
    })
    if body["schema"] != PAPER_SCHEMA or body["mode"] != "offline-paper" or body["scope"] != PAPER_SCOPE:
        raise ValueError("not a native offline paper receipt")
    _hash(body["fixture_sha256"])
    summary = _fields(body["summary"], PAPER_INTS | {
        "states", "halted", "ending_bid_nav_cents", "all_held_marks_fresh",
    })
    for key in PAPER_INTS:
        _integer(summary[key])
    if type(summary["halted"]) is not bool or type(summary["all_held_marks_fresh"]) is not bool:
        raise ValueError("paper status requires booleans")
    states = _fields(summary["states"], PAPER_STATES)
    for value in states.values():
        _integer(value)
    n = _integer(summary["observations"], 1, MAX_EVENTS)
    if (sum(states.values()) != summary["distinct_orders"] or summary["distinct_orders"] > n
            or summary["requested_lots"] != sum(summary[k] for k in (
                "filled_lots", "rejected_lots", "closed_unfilled_lots", "open_unfilled_lots"))
            or summary["ending_cash_cents"] != summary["initial_cash_cents"] - summary["principal_buy_cents"]
            + summary["principal_sell_cents"] - summary["fees_cents"]
            or not summary["reserved_cash_cents"] <= min(summary["ending_cash_cents"], summary["max_reserved_cash_cents"])
            or summary["cash_residual_cents"] or summary["max_position_residual_lots"]
            or summary["expired_orders"] != states["expired"]):
        raise ValueError("paper summary reconciliation mismatch")
    nav = summary["ending_bid_nav_cents"]
    if summary["all_held_marks_fresh"]:
        _integer(nav, summary["ending_cash_cents"])
    elif nav is not None:
        raise ValueError("unmarked NAV must be unknown")
    timeline = body["trajectory"]
    ordinals = sorted({max(1, (i * n + 23) // 24) for i in range(1, 25)})
    if type(timeline) is not list or len(timeline) != len(ordinals):
        raise ValueError("paper trajectory bound or count mismatch")
    names = {"event_ordinal", "cash_cents", "reserved_cash_cents", "bid_nav_cents", "filled_lots",
             "fees_cents", "open_orders", "halted"}
    last_fills = last_fees = 0
    halted = False
    for expected, row in zip(ordinals, timeline, strict=True):
        p = _fields(row, names)
        for key in names - {"bid_nav_cents", "halted"}:
            _integer(p[key])
        if p["bid_nav_cents"] is not None:
            _integer(p["bid_nav_cents"], p["cash_cents"])
        if (p["event_ordinal"] != expected or p["reserved_cash_cents"] > p["cash_cents"]
                or p["filled_lots"] < last_fills or p["fees_cents"] < last_fees
                or p["open_orders"] > expected or type(p["halted"]) is not bool
                or (halted and not p["halted"])):
            raise ValueError("paper trajectory consistency mismatch")
        last_fills, last_fees, halted = p["filled_lots"], p["fees_cents"], p["halted"]
    if timeline[-1] != {
        "event_ordinal": n, "cash_cents": summary["ending_cash_cents"],
        "reserved_cash_cents": summary["reserved_cash_cents"], "bid_nav_cents": nav,
        "filled_lots": summary["filled_lots"], "fees_cents": summary["fees_cents"],
        "open_orders": states["open"] + states["partial"], "halted": summary["halted"],
    }:
        raise ValueError("paper final checkpoint mismatch")
    return {
        "internal_sha256": internal,
        "observations_reported": n,
        "evidence_class": "declared_offline_fixture_receipt",
        "source_recomputed": False,
    }


def _manifest(raw: bytes) -> tuple[list[dict], dict[str, tuple[str, ...]]]:
    m = _fields(_checked_json(raw), {"schema", "items", "lineage"})
    if m["schema"] != MANIFEST_SCHEMA or type(m["items"]) is not list or not 1 <= len(m["items"]) <= MAX_ITEMS:
        raise ValueError("invalid bounded evidence manifest")
    if type(m["lineage"]) is not dict or not 1 <= len(m["lineage"]) <= 127:
        raise ValueError("invalid bounded declared lineage")
    items = []
    ids, names, pins = set(), set(), set()
    for item in m["items"]:
        row = _fields(item, {"id", "kind", "schema", "file", "sha256"})
        target, file, sha = _id(row["id"]), _name(row["file"]), _hash(row["sha256"])
        if type(row["kind"]) is not str or KINDS.get(row["kind"]) != row["schema"] or row["kind"] not in KINDS:
            raise ValueError("unrecognized native evidence kind/schema")
        if target in ids or file.casefold() in names or sha in pins:
            raise ValueError("duplicate item, file or source digest")
        ids.add(target)
        names.add(file.casefold())
        pins.add(sha)
        items.append(row)
    nodes = {}
    for key, value in m["lineage"].items():
        name = _id(key)
        if type(value) is not list or len(value) > 64:
            raise ValueError("lineage children must be bounded arrays")
        nodes[name] = tuple(_id(v) for v in value)
    if any(item not in nodes or not nodes[item] for item in ids):
        raise ValueError("each receipt must declare a nonempty lineage")
    return sorted(items, key=lambda row: row["id"]), {**nodes, ROOT_NODE: tuple(sorted(ids))}


def _class_counts(gate: dict) -> dict:
    counts: dict[str, int] = {}
    for row in gate["declared_sources"]:
        cls = row["class"]
        counts[cls] = counts.get(cls, 0) + 1
    return counts


def _reachable(nodes: dict[str, tuple[str, ...]], target: str) -> dict:
    subset = {}
    pending = [target]
    while pending:
        key = pending.pop()
        if key not in subset:
            subset[key] = nodes[key]
            pending.extend(nodes[key])
    return subset


def build_dossier(manifest: Path, pin: str, policy_path: Path) -> dict:
    """Compose independently pinned aggregate receipts; all claims remain withheld."""
    manifest = _checked_local_path(manifest, exists=True)
    _name(manifest.name)
    raw = _read_pin(manifest, pin, MAX_MANIFEST_BYTES)
    items, nodes = _manifest(raw)
    # The actual reviewed policy is independently pinned in source. Use the
    # same bounded safe read before the policy helper's strict schema check.
    policy_path = _checked_local_path(policy_path, exists=True)
    _read_pin(policy_path, POLICY_SHA256, 65536)
    policy = load_policy(policy_path, POLICY_SHA256)
    combined = assess_lineage(policy, nodes, ROOT_NODE)
    reports = []
    for ordinal, item in enumerate(items, 1):
        if item["file"].casefold() == manifest.name.casefold():
            raise ValueError("manifest cannot be evidence")
        limit = 64 * 1024 if item["kind"] == "external-strategy-receipt" else MAX_RECEIPT_BYTES
        evidence = _read_pin(manifest.parent / item["file"], item["sha256"], limit)
        facts = verify_external(evidence) if item["kind"] == "external-strategy-receipt" else verify_paper(evidence)
        gate = assess_lineage(policy, _reachable(nodes, item["id"]), item["id"])
        reports.append({
            "ordinal": ordinal,
            "receipt_schema": item["schema"],
            "receipt_file_sha256": item["sha256"],
            "receipt_bytes": len(evidence),
            **facts,
            "declared_source_classes": _class_counts(gate),
            "declared_synthetic_lineage_only": gate["synthetic_demo_candidate_only"],
            "commercial_release_cleared": False,
        })
    body = {
        "schema": DOSSIER_SCHEMA,
        "scope": "Local aggregate receipt integrity and declared-lineage routing only; no source or replay verification.",
        "manifest_sha256": pin,
        "source_policy_sha256": POLICY_SHA256,
        "items": reports,
        "counts": {
            "items": len(reports),
            "descriptive_receipts": sum(p["evidence_class"] == "descriptive_returns_receipt" for p in reports),
            "declared_fixture_receipts": sum(p["evidence_class"] == "declared_offline_fixture_receipt" for p in reports),
            "sources_recomputed": 0,
        },
        "declared_unique_source_classes": _class_counts(combined),
        "declared_synthetic_lineage_only": combined["synthetic_demo_candidate_only"],
        "unknown": list(UNKNOWN_DOSSIER),
        "authorization": {
            "commercial_release": False, "model_performance": False, "security_clearance": False,
            "actual_orders": False, "data_redistribution": False, "valuation": False,
        },
    }
    return {**body, "dossier_content_sha256": _sha(canonical(body))}


def dossier_bytes(manifest: Path, pin: str, policy: Path) -> bytes:
    raw = canonical(build_dossier(manifest, pin, policy)) + b"\n"
    if len(raw) > MAX_DOSSIER_BYTES:
        raise ValueError("dossier receipt exceeds bound")
    return raw


def write_dossier(path: Path, manifest: Path, pin: str, policy: Path) -> bytes:
    """Opt-in no-overwrite local sibling output; no publication or directory creation."""
    path = _checked_local_path(path, exists=False)
    _name(path.name)
    if path.parent != manifest.absolute().parent:
        raise ValueError("output must be a fresh sibling in the local evidence directory")
    blob = dossier_bytes(manifest, pin, policy)
    write_receipt(path, blob)
    return blob


def verify_dossier(receipt: Path, receipt_pin: str, manifest: Path, manifest_pin: str, policy: Path) -> dict:
    """Recompute exact dossier using the original local manifest and pinned receipts."""
    raw = _read_pin(receipt, receipt_pin, MAX_DOSSIER_BYTES)
    if raw != dossier_bytes(manifest, manifest_pin, policy):
        raise ValueError("dossier differs from recomposition")
    return {
        "verified": True,
        "dossier_sha256": receipt_pin,
        "scope": "exact local dossier recomposition only",
        "commercial_release_cleared": False,
    }
