"""Fail-closed market source rights routing; declarations, not legal authorization.

This module does not obtain a license, authenticate a provider, connect to a feed,
store a revocable cache, or authorize commercial display or model training.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

SCHEMA = "quantai-market-source-rights-v1"
MAX_RECORD_BYTES = 32 * 1024
BOUND_PREFIX = "user_declared_durable_v1:"
SHA = re.compile(r"[0-9a-f]{64}")
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,47}")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
USES = frozenset({
    "local_analysis", "durable_raw_retention", "revocable_raw_cache", "local_raw_export",
    "public_display", "commercial_display", "raw_redistribution", "derived_export", "ai_training",
})
RETENTION = frozenset({"durable_nonrevocable_local", "revocable_cache", "memory_only", "unknown"})
AUTHORIZATION = frozenset({"operator_declared_reviewed_written", "unverified"})
KEYS = frozenset({
    "schema", "provider_alias", "session", "source_venues", "tape_header_sha256", "terms_sha256", "permission_sha256",
    "authorization", "reviewed_at_utc", "valid_from_utc", "valid_until_utc",
    "revoked_at_utc", "observation_start_utc", "observation_end_utc", "retention", "permitted_uses",
})


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _match(value, pattern, label):
    _need(type(value) is str and pattern.fullmatch(value) is not None, f"invalid {label}")
    return value


def _stamp(value):
    _match(value, UTC, "rights clock")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid rights clock") from exc


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out and key not in {"__proto__", "prototype", "constructor"},
              "invalid or duplicate rights field")
        out[key] = value
    return out


def _constant(_value):
    raise ValueError("nonfinite rights field")


def parse_rights(raw: bytes, expected_sha256: str) -> dict:
    _need(type(raw) is bytes and 0 < len(raw) <= MAX_RECORD_BYTES, "rights record outside bounds")
    _match(expected_sha256, SHA, "rights record pin")
    _need(hashlib.sha256(raw).hexdigest() == expected_sha256, "rights record pin mismatch")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("invalid rights record") from exc
    _need(type(value) is dict and set(value) == KEYS and value["schema"] == SCHEMA,
          "invalid rights schema")
    for key in ("provider_alias", "session"):
        _match(value[key], ALIAS, key)
    for key in ("tape_header_sha256", "terms_sha256", "permission_sha256"):
        _match(value[key], SHA, key)
    for key, allowed in (("authorization", AUTHORIZATION), ("retention", RETENTION)):
        _need(type(value[key]) is str and value[key] in allowed, f"invalid {key}")
    pairs = value["source_venues"]
    _need(type(pairs) is list and 0 < len(pairs) <= 32, "invalid source scope")
    seen = set()
    for row in pairs:
        _need(type(row) is dict and set(row) == {"source", "venue"}, "invalid source/venue")
        pair = (_match(row["source"], ALIAS, "source"), _match(row["venue"], ALIAS, "venue"))
        _need(pair not in seen, "duplicate source/venue")
        seen.add(pair)
    uses = value["permitted_uses"]
    _need(type(uses) is list and len(uses) <= len(USES) and
          all(type(x) is str and x in USES for x in uses) and len(uses) == len(set(uses)),
          "invalid permitted uses")
    reviewed, start = _stamp(value["reviewed_at_utc"]), _stamp(value["valid_from_utc"])
    end = None if value["valid_until_utc"] is None else _stamp(value["valid_until_utc"])
    revoked = None if value["revoked_at_utc"] is None else _stamp(value["revoked_at_utc"])
    observation_start = _stamp(value["observation_start_utc"])
    observation_end = None if value["observation_end_utc"] is None else _stamp(value["observation_end_utc"])
    _need(observation_end is None or observation_start < observation_end, "invalid authorized observation interval")
    _need(end is None or start < end, "rights expiry precedes effective date")
    _need(revoked is None or start <= revoked, "revocation precedes effective date")
    # An unverified record may be inspected but can never authorize admission.
    # Require the two evidence pins to be explicit, not an all-zero placeholder.
    _need(all(value[k] != "0" * 64 for k in ("terms_sha256", "permission_sha256", "tape_header_sha256")),
          "rights evidence pin is missing")
    _need(reviewed.year >= 1970 and start.year >= 1970, "rights clock outside bound")
    return value


def source_scope(tape: dict) -> tuple[str, set[tuple[str, str]]]:
    return tape["session"], {(row["source"], row["venue"]) for row in tape["instruments"]}


def header_sha256(tape: dict) -> str:
    header = {key: tape[key] for key in ("schema", "session", "declaredMaxAgeSeconds", "instruments")}
    return hashlib.sha256(json.dumps(header, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                                     allow_nan=False).encode("ascii")).hexdigest()


def review_rights(raw: bytes, expected_sha256: str, *, as_of_utc: str,
                  session: str | None = None, source_venues: set[tuple[str, str]] | None = None,
                  tape_header_sha256: str | None = None, observation_bounds: tuple[str, str] | None = None,
                  capture_utc: str | None = None, export: bool = False) -> dict:
    """Review metadata only; exact source scope is mandatory for actual archive use."""
    record = parse_rights(raw, expected_sha256)
    now, reviewed, start = (_stamp(v) for v in
                            (as_of_utc, record["reviewed_at_utc"], record["valid_from_utc"]))
    end = None if record["valid_until_utc"] is None else _stamp(record["valid_until_utc"])
    revoked = None if record["revoked_at_utc"] is None else _stamp(record["revoked_at_utc"])
    declared = {(r["source"], r["venue"]) for r in record["source_venues"]}
    uses = set(record["permitted_uses"])
    reasons = []
    if record["authorization"] != "operator_declared_reviewed_written":
        reasons.append("authorization_unverified")
    if not (reviewed <= now and start <= now):
        reasons.append("authority_not_yet_effective_or_reviewed")
    if end is not None and now >= end:
        reasons.append("authority_expired")
    if revoked is not None and now >= revoked:
        reasons.append("authority_revoked")
    if "local_analysis" not in uses:
        reasons.append("local_analysis_not_declared")
    supplied = (session, source_venues, tape_header_sha256, observation_bounds)
    scope_checked = all(v is not None for v in supplied)
    if any(v is not None for v in supplied) and not scope_checked:
        reasons.append("incomplete_source_binding")
    if scope_checked:
        if (session != record["session"] or source_venues != declared
                or tape_header_sha256 != record["tape_header_sha256"]):
            reasons.append("exact_source_binding_mismatch")
        begin, finish = (_stamp(v) for v in observation_bounds)
        obs_start = _stamp(record["observation_start_utc"])
        obs_end = None if record["observation_end_utc"] is None else _stamp(record["observation_end_utc"])
        if not obs_start <= begin <= finish or (obs_end is not None and finish >= obs_end):
            reasons.append("observation_outside_declared_scope")
    if capture_utc is not None:
        capture = _stamp(capture_utc)
        if not start <= capture <= now or (end is not None and capture >= end) or (revoked is not None and capture >= revoked):
            reasons.append("capture_outside_declared_authority")
    if export and "local_raw_export" not in uses:
        reasons.append("local_raw_export_not_declared")
    retention = record["retention"]
    route = "blocked"
    if not reasons:
        if retention == "durable_nonrevocable_local":
            # The existing append-only archive has no expiry/deletion path. Finite
            # or revocable terms never belong there, even before they expire.
            if end is not None or revoked is not None or "durable_raw_retention" not in uses:
                reasons.append("durable_retention_not_declared_indefinitely")
            elif not scope_checked or capture_utc is None:
                route = "durable_candidate_needs_exact_capture_binding"
            else:
                route = "durable_local_archive_declared"
        elif retention == "revocable_cache" and "revocable_raw_cache" in uses:
            route = "revocable_store_required_not_implemented"
        elif retention == "memory_only":
            route = "memory_only_no_archive"
        else:
            reasons.append("retention_scope_unresolved")
    return {
        "schema": SCHEMA, "rights_record_sha256": expected_sha256, "as_of_utc": as_of_utc,
        "route": route, "reasons": reasons, "source_binding_checked": scope_checked,
        "durable_archive_declared": route == "durable_local_archive_declared",
        "declared_local_export": route == "durable_local_archive_declared" and "local_raw_export" in uses,
        "provider_entitlement_verified": False, "commercial_access_enabled": False,
        "public_display_enabled": False, "raw_redistribution_enabled": False, "derived_export_enabled": False,
        "ai_training_enabled": False,
        "revocable_storage_enabled": False, "lawful_access_or_deletion_verified": False,
    }


def bound_scope(raw: bytes, expected_sha256: str, *, tape: dict, capture_utc: str,
                as_of_utc: str, export: bool = False) -> str:
    session, sources = source_scope(tape)
    events = [row["eventUtc"] for row in tape["events"]]
    _need(bool(events), "rights or capture require observed events")
    decision = review_rights(raw, expected_sha256, as_of_utc=as_of_utc, session=session,
                             source_venues=sources, tape_header_sha256=header_sha256(tape),
                             observation_bounds=(min(events), max(events)), capture_utc=capture_utc, export=export)
    _need(decision["durable_archive_declared"], "rights or capture not eligible for durable archive")
    return BOUND_PREFIX + expected_sha256


def is_bound_scope(value) -> bool:
    return type(value) is str and value.startswith(BOUND_PREFIX) and SHA.fullmatch(value[len(BOUND_PREFIX):]) is not None
