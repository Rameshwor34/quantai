"""Local intake-to-validation handoff: privacy-preserving, no validation dispatch."""
from __future__ import annotations

import re
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import (
    MAX_RECEIPT,
    bounded_json,
    digest,
    enum,
    evidence,
    fields,
    filename,
    pin,
    pinned_read,
    require,
)

SCHEMA = "quantai-intake-validation-handoff-manifest-v1"
RECEIPT = "quantai-intake-validation-handoff-v1"
MAX_MANIFEST = 16384
FAMILY = {"strategy": "strategy", "forecast": "forecast", "portfolio": "portfolio", "fill": "ledger"}
NATIVE_GOOD = {"native_parser_admitted_not_validated", "envelope_only_requires_reconciliation"}
PREFLIGHT_STATUS = {"blocked", "rights_review_required", "preflight_ready_for_designated_native_validation"}
PREFLIGHT_FIELDS = {
    "schema", "scope", "status", "expected_family", "detected_family", "expected_format", "detected_format",
    "source", "metadata", "shape_status", "native_admission_status", "actual_native_validation_run",
    "source_rights_verified", "diagnostics", "limitations",
}
RECEIPT_FIELDS = {
    "schema", "scope", "manifest_sha256", "family", "revision", "prior_handoff_receipt_sha256",
    "preflight_receipt_sha256", "native_receipt_sha256", "links", "checklist", "decision", "required_actions",
    "assertions", "limitations",
}
SOURCE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.(json|csv|txt)\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)


def _frame(raw: bytes, checksum: str, expected: set[str]) -> dict:
    doc = fields(bounded_json(raw), expected | {checksum}).copy()
    checksum_value = pin(doc.pop(checksum))
    require(digest(canonical(doc)) == checksum_value, "body digest mismatch")
    require(canonical({**doc, checksum: checksum_value}) + b"\n" == raw, "noncanonical receipt")
    return doc


def _source_filename(value) -> str:
    match = SOURCE_NAME.fullmatch(value) if type(value) is str else None
    require(match is not None and DEVICE.fullmatch(value.rsplit(".", 1)[0]) is None,
            "safe local source basename required")
    return value


def _bounded_count(value, maximum):
    require(type(value) is int and 0 <= value <= maximum, "invalid bounded count")
    return value


def inspect_preflight(raw: bytes, family: str) -> dict:
    doc = _frame(raw, "body_sha256", PREFLIGHT_FIELDS)
    require(doc["schema"] == preflight.RESULT and doc["scope"] == "local_private_schema_diagnostics_only",
            "unsupported preflight frame")
    require(doc["expected_family"] == family, "preflight family mismatch")
    require(doc["actual_native_validation_run"] is False and doc["source_rights_verified"] is False,
            "invalid preflight scope claims")
    status = enum(doc["status"], PREFLIGHT_STATUS)
    source = fields(doc["source"], {"bytes", "pin_status", "record_count"})
    metadata = fields(doc["metadata"], {"bytes", "pin_status", "declaration_status", "rights_status"})
    _bounded_count(source["bytes"], preflight.FAMILIES[family][1])
    _bounded_count(metadata["bytes"], preflight.MAX_METADATA)
    if source["record_count"] is not None:
        _bounded_count(source["record_count"], 100000)
    for item in (source, metadata):
        enum(item["pin_status"], {"not_checked", "not_supplied", "matched_byte_identity_only", "mismatch"})
    rights = enum(metadata["rights_status"], {
        "not_declared", "unknown_or_not_verified", "user_declared_authorized_not_verified",
    })
    enum(metadata["declaration_status"], {"admitted", "blocked"})
    enum(doc["shape_status"], {"admitted", "blocked"})
    native = enum(doc["native_admission_status"], NATIVE_GOOD | {
        "not_run_shape_or_metadata_blocked", "native_parser_rejected",
    })
    ready = (
        doc["shape_status"] == "admitted" and metadata["declaration_status"] == "admitted"
        and native in NATIVE_GOOD
    )
    require((status != "blocked") == ready, "inconsistent preflight readiness")
    if ready:
        require(doc["detected_family"] == family and doc["expected_format"] == preflight.FAMILIES[family][0]
                and doc["detected_format"] == doc["expected_format"], "inconsistent family or format")
        require((status == "preflight_ready_for_designated_native_validation")
                == (rights == "user_declared_authorized_not_verified"), "inconsistent rights declaration")
        require(native == ("envelope_only_requires_reconciliation" if family == "fill"
                           else "native_parser_admitted_not_validated"), "inconsistent admission type")
    if ready:
        require(source["bytes"] > 0 and metadata["bytes"] > 0
                and source["pin_status"] not in ("not_checked", "mismatch")
                and metadata["pin_status"] not in ("not_checked", "mismatch"), "inconsistent preflight pin status")
    diagnostics = doc["diagnostics"]
    require(type(diagnostics) is list and len(diagnostics) <= 3*(preflight.MAX_ISSUES+1),
            "bounded diagnostic list required")
    for item in diagnostics:
        item = fields(item, {"code", "section", "known_fields", "occurrences", "remediation"})
        code = enum(item["code"], preflight.REMEDIATION)
        require(item["remediation"] == preflight.REMEDIATION[code], "unknown diagnostic text")
        require(type(item["section"]) is str and type(item["known_fields"]) is list,
                "invalid diagnostic shape")
        _bounded_count(item["occurrences"], 1000000)
        require(item["occurrences"] > 0, "zero diagnostic occurrences")
        if ready:
            require(code == "rights_unknown", "ready preflight contains blocking diagnostics")
    return doc


def _item(parent: Path, item, limit: int, seen: set[str], *, source=False) -> tuple[bytes, str]:
    item = fields(item, {"file", "sha256"})
    name = (_source_filename if source else filename)(item["file"])
    require(name.casefold() not in seen, "duplicate handoff file identity")
    seen.add(name.casefold())
    expected = pin(item["sha256"])
    return pinned_read(parent / name, expected, limit), expected


def _prior(raw: bytes, family: str, revision: int) -> None:
    doc = _frame(raw, "content_sha256", RECEIPT_FIELDS)
    require(doc["schema"] == RECEIPT and doc["scope"] == "local_intake_to_native_receipt_handoff_only"
            and doc["family"] == family and type(doc["revision"]) is int and doc["revision"] == revision - 1,
            "prior handoff revision or family mismatch")
    if revision == 2:
        require(doc["prior_handoff_receipt_sha256"] is None, "prior genesis must not reference a predecessor")
    else:
        pin(doc["prior_handoff_receipt_sha256"])


def _compare_declarations(family, raw_metadata, native):
    # Only compare fields actually carried in the native aggregate. Exact
    # preflight metadata byte provenance is absent from all four native receipts.
    if raw_metadata is None:
        return "unknown_no_metadata_supplied"
    issues = preflight.Issues()
    declaration, _ = preflight._metadata(raw_metadata, family, issues)
    if declaration is None or issues.has_block():
        return "unknown_metadata_not_admitted"
    if family == "fill":
        return "unknown_native_receipt_does_not_carry_declared_fields"
    native_declaration = native.get("declarations")
    if type(native_declaration) is not dict:
        return "unknown_native_declarations_missing"
    shared = set(declaration) & set(native_declaration)
    if not shared:
        return "unknown_native_receipt_does_not_carry_declared_fields"
    if any(type(declaration[k]) is not type(native_declaration[k])
           or declaration[k] != native_declaration[k] for k in shared):
        return "shared_declarations_mismatch"
    return ("all_declared_fields_equal_not_metadata_identity" if shared == set(declaration)
            else "shared_subset_equal_remaining_unknown")


def handoff(path: Path, expected: str) -> dict:
    manifest = fields(bounded_json(pinned_read(path, expected, MAX_MANIFEST)), {
        "schema", "family", "revision", "prior_handoff", "preflight_receipt", "native_receipt",
        "source", "metadata",
    })
    require(manifest["schema"] == SCHEMA, "unsupported handoff manifest")
    family = enum(manifest["family"], FAMILY)
    revision = manifest["revision"]
    require(type(revision) is int and 1 <= revision <= 32, "revision outside bounded domain")
    seen = {path.name.casefold()}
    parent = path.parent
    prior_pin = None
    if revision == 1:
        require(manifest["prior_handoff"] is None, "genesis must not name a predecessor")
    else:
        require(manifest["prior_handoff"] is not None, "independently pinned predecessor required")
        prior_raw, prior_pin = _item(parent, manifest["prior_handoff"], MAX_RECEIPT, seen)
        _prior(prior_raw, family, revision)
    pre_raw, pre_pin = _item(parent, manifest["preflight_receipt"], MAX_RECEIPT, seen)
    native_raw, native_pin = _item(parent, manifest["native_receipt"], MAX_RECEIPT, seen)
    require(pre_pin != native_pin and prior_pin not in (pre_pin, native_pin), "duplicate receipt identities")
    pre = inspect_preflight(pre_raw, family)
    facts = evidence(FAMILY[family], native_raw, native_pin)
    native = bounded_json(native_raw)
    source = metadata = source_pin = metadata_pin = None
    if manifest["source"] is not None:
        source, source_pin = _item(parent, manifest["source"], preflight.FAMILIES[family][1], seen, source=True)
    if manifest["metadata"] is not None:
        metadata, metadata_pin = _item(parent, manifest["metadata"], preflight.MAX_METADATA, seen, source=True)

    # Equal lengths are not identity. A different length is observable mismatch.
    lengths = ("different_recorded_source_lengths" if pre["source"]["bytes"] != native["input"]["bytes"]
               else "equal_lengths_not_identity")
    source_link = "unknown_no_original_preflight_source_digest"
    if source is not None:
        source_link = ("supplied_source_matches_native_input_digest_only"
                       if digest(source) == facts["input_sha"] and len(source) == native["input"]["bytes"]
                       else "supplied_source_differs_from_native_input")
    pre_replay = "not_run_missing_source_or_metadata"
    if source is not None and metadata is not None:
        # Replay only preflight, never any strategy/forecast/portfolio/ledger validation.
        sp = source_pin if pre["source"]["pin_status"] == "matched_byte_identity_only" else None
        mp = metadata_pin if pre["metadata"]["pin_status"] == "matched_byte_identity_only" else None
        recomputed = preflight.receipt_bytes(source, expected_family=family, metadata=metadata,
                                           expected_source_sha256=sp, expected_metadata_sha256=mp)
        pre_replay = ("supplied_inputs_reproduce_redacted_diagnostics_only" if recomputed == pre_raw
                      else "supplied_inputs_do_not_reproduce_diagnostics")
    declaration_link = _compare_declarations(family, metadata, native)
    reasons = []
    if pre["status"] == "blocked":
        reasons.append("resolve_preflight_blockers")
    if pre["metadata"]["rights_status"] != "user_declared_authorized_not_verified":
        reasons.append("review_declared_source_rights")
    if facts["support"] in ("support_withheld", "reconciliation_blocked"):
        reasons.append("resolve_native_support_or_reconciliation")
    if lengths == "different_recorded_source_lengths":
        reasons.append("investigate_different_recorded_source_lengths")
    if source_link == "supplied_source_differs_from_native_input":
        reasons.append("resolve_supplied_source_native_digest_mismatch")
    if pre_replay == "supplied_inputs_do_not_reproduce_diagnostics":
        reasons.append("resolve_preflight_diagnostic_replay_mismatch")
    if declaration_link == "shared_declarations_mismatch":
        reasons.append("resolve_native_shared_declaration_mismatch")
    checklist = {
        "preflight_status": pre["status"], "parser_or_envelope_status": pre["native_admission_status"],
        "preflight_rights_declaration": pre["metadata"]["rights_status"],
        "native_support_category": facts["support"],
    }
    links = {
        "recorded_source_length_comparison": lengths,
        "original_preflight_source_identity": "unknown_redacted_by_design",
        "supplied_source_vs_native_input": source_link,
        "supplied_preflight_diagnostic_replay": pre_replay,
        "native_vs_supplied_metadata_declarations": declaration_link,
        "native_metadata_byte_identity": "unknown_no_native_metadata_digest",
    }
    unresolved = source is None or metadata is None or pre_replay != "supplied_inputs_reproduce_redacted_diagnostics_only"
    # No status asserts that original preflight and native inputs are identical.
    decision = "blocked" if reasons else ("review_inputs_requested" if unresolved else "packaged_for_review_only")
    if source is None:
        reasons.append("optionally_supply_private_source_and_separate_pin")
    if metadata is None:
        reasons.append("optionally_supply_private_metadata_and_separate_pin")
    body = {
        "schema": RECEIPT, "scope": "local_intake_to_native_receipt_handoff_only",
        "manifest_sha256": expected, "family": family, "revision": revision,
        "prior_handoff_receipt_sha256": prior_pin, "preflight_receipt_sha256": pre_pin,
        "native_receipt_sha256": native_pin, "links": links, "checklist": checklist, "decision": decision,
        "required_actions": sorted(set(reasons)),
        "assertions": {
            "original_preflight_source_identity_established": False, "metadata_identity_established": False,
            "native_validation_dispatched": False, "native_original_arithmetic_replayed": False,
            "actual_review_or_approval": False, "rights_verified": False, "performance_validated": False,
            "customer_traction_inferred": False, "trade_authorized": False,
        },
        "limitations": [
            "Preflight intentionally omits source and metadata digests; matching redacted diagnostics is not proof of original bytes.",
            "Caller pins establish supplied byte identity only; native receipt producer authenticity is unknown.",
            "Shared declarations are a comparison of carried values, not metadata file identity or ownership rights.",
            "Portfolio and ledger native evidence validation is restricted to envelope and selected status checks.",
            "The previous receipt is pinned and structurally checked only; full historical chain is not authenticated.",
            "No automatic selection, dispatch, pooled score, remediation execution, external communication or trade.",
            "Digest commitments can be identifiable; keep local unless deliberately shared.",
        ],
    }
    return {**body, "content_sha256": digest(canonical(body))}


def receipt_bytes(path: Path, expected: str) -> bytes:
    return canonical(handoff(path, expected)) + b"\n"


def persist(path: Path, raw: bytes) -> None:
    write_receipt(path, raw)
