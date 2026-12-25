"""Bounded differential conformance of equivalent local HTTP representations.

Semantic identity is separate from the generated target/body/media digest.
No raw responses or wire variants are retained in conformance reports.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from quantai_api import schemas
from quantai_api.consumer_contract import ConsumerContract, verify_consumer_report, verify_declared_response
from quantai_api.contract import canonical_json
from quantai_api.offline_client import (
    ClientContractError,
    RequestRecipe,
    RunQuery,
    _assert_recipe,
    _parse_json,
    build_recipe,
)
from quantai_api.recipe_document import import_document
from quantai_api.resilience import MAX_QUERY_BYTES, MAX_REQUEST_BYTES, _strict_json

PLAN_VERSION = "quantai-conformance-plan-v1"
REPORT_VERSION = "quantai-conformance-report-v1"
MAX_CASES = 3
MAX_PLAN_BYTES = 128 * 1024
MAX_CONFORMANCE_ENVELOPE = 256 * 1024
_ALLOWED = {("GET", "/runs"), ("POST", "/runs"), ("POST", "/mine/operating-cost")}
_SCOPE = (
    "Local deterministic conformance only. Wire digests cover generated target/body/media, not full transport frames. "
    "Consumer receipts bind the canonical reference recipe, not the alternate wire bytes. "
    "No raw request/response retention, network, retries, financial outcomes or execution authenticity claims."
)


def _sha(data: bytes | dict) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else canonical_json(data)).hexdigest()


def parse_conformance_input(raw: bytes) -> dict:
    return _parse_json(raw, max_bytes=MAX_CONFORMANCE_ENVELOPE)


def _encode_query(values: dict, *, reverse=False) -> str:
    return urlencode(sorted(values.items(), reverse=reverse), quote_via=quote, safe="")


def _query_values(target: str) -> dict:
    parts = urlsplit(target)
    raw = parts.query
    if len(raw.encode("ascii")) > MAX_QUERY_BYTES or re.search(r"%(?![0-9A-Fa-f]{2})", raw):
        raise ClientContractError("invalid bounded query encoding")
    pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=32, errors="strict")
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ClientContractError("duplicate query parameter")
    for key in ("limit", "offset", "seed", "cost_bps"):
        if key in values:
            if not re.fullmatch(r"[0-9]{1,8}", values[key]):
                raise ClientContractError("invalid integer query encoding")
            values[key] = int(values[key])
    return values


def _semantics(recipe: RequestRecipe) -> dict:
    if (recipe.method, recipe.route) not in _ALLOWED or recipe.if_none_match is not None:
        raise ClientContractError("unsupported conformance operation or conditional request")
    if recipe.method == "GET":
        values = RunQuery.model_validate(_query_values(recipe.target)).model_dump(exclude_none=True)
        values.setdefault("limit", 50)
        values.setdefault("offset", 0)
        if values["limit"] > 50:
            raise ClientContractError("conformance catalogue limit exceeds bounded witness")
        if "splitter" in values:
            values["splitter"] = {"purged_walk_forward": "pwf", "random_kfold": "kfold"}.get(values["splitter"], values["splitter"])
        return values
    model = schemas.RunRequest if recipe.route == "/runs" else schemas.MineOperatingRequest
    return model.model_validate(json.loads(recipe.body)).model_dump(mode="json")


def semantic_fingerprint(recipe: RequestRecipe) -> str:
    """Hash validated semantic values including defaults; never change recipe identity."""
    try:
        _assert_recipe(recipe)
        return _sha({"contract_sha256": recipe.contract_sha256, "method": recipe.method,
                     "route": recipe.route, "operation_id": recipe.operation_id, "values": _semantics(recipe)})
    except (TypeError, ValueError, UnicodeError, AttributeError, RecursionError):
        raise ClientContractError("invalid conformance semantic request") from None


@dataclass(frozen=True)
class WireVariant:
    name: str
    method: str
    target: str = field(repr=False)
    body: bytes = field(repr=False)
    media_type: str | None


def _wire_recipe(consumer: ConsumerContract, reference: RequestRecipe, wire: WireVariant) -> RequestRecipe:
    if (wire.method != reference.method or not isinstance(wire.target, str) or not wire.target.startswith("/")
            or wire.target.startswith("//") or "\\" in wire.target or "#" in wire.target or "://" in wire.target
            or not wire.target.isascii() or len(wire.target) > MAX_QUERY_BYTES + 64
            or any(ord(c) < 33 or ord(c) == 127 for c in wire.target)
            or not isinstance(wire.body, bytes) or len(wire.body) > MAX_REQUEST_BYTES):
        raise ClientContractError("invalid generated local wire representation")
    parts = urlsplit(wire.target)
    if parts.scheme or parts.netloc or parts.fragment or parts.path not in (reference.route, "/api" + reference.route):
        raise ClientContractError("wire route differs from admitted canonical route")
    if wire.method == "GET":
        if wire.body or wire.media_type is not None:
            raise ClientContractError("GET wire representation cannot have a body")
        return build_recipe(consumer.admitted, "GET", reference.route, query=_query_values(wire.target))
    if parts.query or wire.media_type not in ("application/json", "application/vnd.quantai+json"):
        raise ClientContractError("unsupported wire JSON encoding")
    _strict_json(wire.body)
    return build_recipe(consumer.admitted, "POST", reference.route, body=json.loads(wire.body))


def assert_equivalent(consumer: ConsumerContract, reference: RequestRecipe, wire: WireVariant) -> str:
    """Reparse generated wire bytes and reject semantic mismatch before local transport."""
    try:
        candidate = _wire_recipe(consumer, reference, wire)
        expected = semantic_fingerprint(reference)
        if semantic_fingerprint(candidate) != expected:
            raise ClientContractError("wire input differs semantically from reference")
        return expected
    except (ValueError, TypeError, AttributeError, UnicodeError, RecursionError):
        raise ClientContractError("wire representation is not equivalent to reviewed recipe") from None


def _variants(reference: RequestRecipe) -> tuple[WireVariant, ...]:
    values = _semantics(reference)
    if reference.method == "GET":
        explicit = reference.route + "?" + _encode_query(values)
        alter = values.copy()
        if "splitter" in alter:
            alter["splitter"] = {"pwf": "purged_walk_forward", "kfold": "random_kfold"}[alter["splitter"]]
        alternate = reference.route + "?" + _encode_query(alter, reverse=True)
        return (
            WireVariant("reference", "GET", reference.target, b"", None),
            WireVariant("api_alias", "GET", "/api" + reference.target, b"", None),
            WireVariant("explicit_defaults", "GET", explicit, b"", None),
            WireVariant("alternate_query_order", "GET", alternate, b"", None),
        )
    expanded = canonical_json(values)
    alter = dict(reversed(list(values.items())))
    if reference.route == "/runs":
        alter["splitter"] = {"pwf": "purged_walk_forward", "kfold": "random_kfold"}[values["splitter"]]
    pretty = json.dumps(alter, indent=2, ensure_ascii=True, allow_nan=False).encode("utf-8")
    return (
        WireVariant("reference", "POST", reference.target, reference.body, "application/json"),
        WireVariant("api_alias", "POST", "/api" + reference.target, reference.body, "application/json"),
        WireVariant("explicit_defaults", "POST", reference.target, expanded, "application/json"),
        WireVariant("alternate_json_encoding", "POST", reference.target, pretty, "application/vnd.quantai+json"),
    )


def _wire_meta(consumer: ConsumerContract, reference: RequestRecipe, wire: WireVariant) -> dict:
    semantic = assert_equivalent(consumer, reference, wire)
    target = wire.target.encode("ascii")
    data = {"name": wire.name, "method": wire.method, "semantic_request_sha256": semantic,
            "wire_target_sha256": _sha(target), "wire_target_bytes": len(target),
            "wire_body_sha256": _sha(wire.body), "wire_body_bytes": len(wire.body),
            "wire_media_type": wire.media_type}
    wire_identity = {k: v for k, v in data.items() if k not in ("name", "semantic_request_sha256")}
    return data | {"wire_representation_sha256": _sha(wire_identity)}


def _prepare(consumer: ConsumerContract, documents: list[dict]):
    if not isinstance(documents, list) or not 1 <= len(documents) <= MAX_CASES:
        raise ClientContractError("conformance plan must contain 1–3 reviewed recipes")
    if len(canonical_json({"documents": documents})) > MAX_PLAN_BYTES:
        raise ClientContractError("conformance recipe settings exceed size limit")
    prepared = []
    seen = set()
    for document in documents:
        recipe = import_document(consumer.admitted, document)
        consumer.rule(recipe, 200)
        identity = (recipe.method, recipe.route)
        if identity in seen:
            raise ClientContractError("conformance plan permits one case per operation")
        seen.add(identity)
        fingerprint = semantic_fingerprint(recipe)
        variants = _variants(recipe)
        metas = [_wire_meta(consumer, recipe, wire) for wire in variants]
        prepared.append((document, recipe, fingerprint, variants, metas))
    return prepared


def make_plan(consumer: ConsumerContract, documents: list[dict]) -> dict:
    prepared = _prepare(consumer, documents)
    value = {"version": PLAN_VERSION, "contract_sha256": consumer.admitted.schema_sha256,
             "rules_sha256": consumer.rules_sha256, "documents": json.loads(canonical_json(documents)),
             "cases": [{"recipe_sha256": recipe.recipe_sha256, "semantic_request_sha256": semantic,
                        "method": recipe.method, "route_template": recipe.route, "variants": metas}
                       for _, recipe, semantic, _, metas in prepared],
             "attempt_limit": 4 * len(prepared),
             "scope": "Explicit portable plan includes reviewed synthetic settings; generated wire bytes are not exported."}
    value["plan_sha256"] = _sha(value)
    if len(canonical_json(value)) > MAX_PLAN_BYTES:
        raise ClientContractError("conformance plan exceeds size bound")
    return value


def verify_plan(consumer: ConsumerContract, plan: dict):
    if not isinstance(plan, dict) or plan.get("version") != PLAN_VERSION or "documents" not in plan:
        raise ClientContractError("invalid conformance plan")
    rebuilt = make_plan(consumer, plan["documents"])
    if canonical_json(rebuilt) != canonical_json(plan):
        raise ClientContractError("conformance plan pin, variant or digest mismatch")
    return _prepare(consumer, plan["documents"])


def review_plan(consumer: ConsumerContract, plan: dict) -> dict:
    verify_plan(consumer, plan)
    return {"version": PLAN_VERSION, "plan_sha256": plan["plan_sha256"], "contract_sha256": plan["contract_sha256"],
            "rules_sha256": plan["rules_sha256"], "cases": plan["cases"], "attempt_limit": plan["attempt_limit"],
            "executed": False, "scope": "Preflight only; variants are semantically validated, not yet executed."}


def _local_client(client):
    from fastapi.testclient import TestClient

    if (not isinstance(client, TestClient) or client.base_url.host not in {"testserver", "localhost", "127.0.0.1", "::1"}
            or client.auth is not None or client.cookies or any(k.lower() in {"authorization", "cookie", "proxy-authorization"}
                                                               for k in client.headers)):
        raise ClientContractError("conformance requires credential-free local TestClient")


def _outcome(meta: dict, state: str, report: dict | None = None) -> dict:
    return {"wire": meta, "state": state, "consumer_report": report,
            "failure_code": "local_verification_failed" if state == "verification_failure" else None}


def _comparison(reference: dict, candidate: dict) -> dict:
    if reference["state"] != "verified_success" or candidate["state"] != "verified_success":
        return {"state": "unavailable", "status_codes": [
            row["consumer_report"]["receipt"]["status_code"] if row["consumer_report"] else None
            for row in (reference, candidate)], "body_digest_match": None, "body_size_match": None,
                "etag_match": None, "provenance_match": None, "evidence_level_match": None}
    a, b = reference["consumer_report"], candidate["consumer_report"]
    ar, br = a["receipt"], b["receipt"]
    checks = {"body_digest_match": ar["response_sha256"] == br["response_sha256"],
              "body_size_match": ar["response_bytes"] == br["response_bytes"],
              "etag_match": ar["etag"] == br["etag"], "provenance_match": ar["provenance"] == br["provenance"],
              "evidence_level_match": a["evidence_level"] == b["evidence_level"]}
    return {"state": "match" if all(checks.values()) else "difference",
            "status_codes": [ar["status_code"], br["status_code"]], **checks}


def _report(plan: dict, outcomes: list[list[dict]]) -> dict:
    cases = []
    totals = {key: 0 for key in ("match", "difference", "unavailable")}
    states = {key: 0 for key in ("verified_success", "verified_error", "verification_failure")}
    for case, rows in zip(plan["cases"], outcomes, strict=True):
        comparisons = [_comparison(rows[0], row) for row in rows]
        for result in comparisons:
            totals[result["state"]] += 1
        for row in rows:
            states[row["state"]] += 1
        cases.append({"recipe_sha256": case["recipe_sha256"], "semantic_request_sha256": case["semantic_request_sha256"],
                      "outcomes": rows, "comparisons_to_reference": comparisons})
    value = {"version": REPORT_VERSION, "plan_sha256": plan["plan_sha256"], "contract_sha256": plan["contract_sha256"],
             "rules_sha256": plan["rules_sha256"], "attempt_count": sum(states.values()),
             "verification_counts": states, "comparison_counts": totals, "cases": cases,
             "scope": _SCOPE}
    return value | {"conformance_report_sha256": _sha(value)}


def execute_conformance(client, consumer: ConsumerContract, plan: dict) -> dict:
    prepared = verify_plan(consumer, plan)
    _local_client(client)
    all_outcomes = []
    for _, recipe, _, variants, metas in prepared:
        outcomes = []
        for wire, meta in zip(variants, metas, strict=True):
            try:
                _local_client(client)
                assert_equivalent(consumer, recipe, wire)
                headers = {"Accept": "application/json"}
                if wire.media_type is not None:
                    headers["Content-Type"] = wire.media_type
                response = client.request(wire.method, wire.target, content=wire.body or None, headers=headers,
                                          follow_redirects=False)
                report = verify_declared_response(consumer, recipe, status=response.status_code,
                                                  headers=dict(response.headers), body=response.content)
                state = "verified_success" if response.status_code == 200 else "verified_error"
                outcomes.append(_outcome(meta, state, report))
            except Exception:
                # A failed verification is not retried and does not retain the raw response or error.
                outcomes.append(_outcome(meta, "verification_failure"))
        all_outcomes.append(outcomes)
    return _report(plan, all_outcomes)


def verify_conformance_report(consumer: ConsumerContract, plan: dict, report: dict) -> dict:
    prepared = verify_plan(consumer, plan)
    if not isinstance(report, dict) or not isinstance(report.get("cases"), list) or len(report["cases"]) != len(prepared):
        raise ClientContractError("invalid conformance report")
    all_outcomes = []
    for (doc, recipe, _, _, metas), case in zip(prepared, report["cases"], strict=True):
        if not isinstance(case, dict) or not isinstance(case.get("outcomes"), list) or len(case["outcomes"]) != len(metas):
            raise ClientContractError("invalid conformance case outcomes")
        rows = []
        for meta, row in zip(metas, case["outcomes"], strict=True):
            if not isinstance(row, dict) or set(row) != {"wire", "state", "consumer_report", "failure_code"}:
                raise ClientContractError("invalid conformance outcome")
            if row["state"] == "verification_failure":
                expected = _outcome(meta, "verification_failure")
            elif row["state"] in ("verified_success", "verified_error"):
                child = row["consumer_report"]
                verify_consumer_report(consumer, doc, child)
                if child["receipt"]["recipe_sha256"] != recipe.recipe_sha256:
                    raise ClientContractError("response is not bound to canonical reference recipe")
                state = "verified_success" if child["receipt"]["status_code"] == 200 else "verified_error"
                expected = _outcome(meta, state, child)
            else:
                raise ClientContractError("unknown conformance outcome")
            if canonical_json(expected) != canonical_json(row):
                raise ClientContractError("conformance wire, receipt or state mismatch")
            rows.append(expected)
        all_outcomes.append(rows)
    rebuilt = _report(plan, all_outcomes)
    if canonical_json(rebuilt) != canonical_json(report):
        raise ClientContractError("conformance comparison metadata or digest mismatch")
    return {"version": REPORT_VERSION, "conformance_report_sha256": report["conformance_report_sha256"],
            "metadata_integrity_verified": True, "raw_response_reverified": False,
            "comparison_counts": rebuilt["comparison_counts"], "scope": _SCOPE}
