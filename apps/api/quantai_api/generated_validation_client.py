"""Pinned generated validation OpenAPI client using only admitted TestClient transport."""
from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest, pin, require
from quantai_api.contract import _validate_refs
from quantai_api.generated_validation import (
    MAX_OUTPUT,
    OPENAPI,
    ROUTE,
    VERSION,
    GeneratedResponse,
    expected_response,
    load_fixture,
    request_for,
)
from quantai_api.local_transport import admit_local_client, send_local
from quantai_api.offline_client import _parse_json

MAX_SCHEMA = 65536


@dataclass(frozen=True, slots=True)
class VerifiedGeneratedValidation:
    family: str
    units: str
    status: str
    openapi_sha256: str
    source_sha256: str
    metadata_sha256: str
    native_receipt_sha256: str
    preflight_sha256: str
    redacted_summary_sha256: str
    exact_native_bytes_verified: bool = True
    exact_preflight_bytes_verified: bool = True
    exact_summary_bytes_verified: bool = True
    actual_independent_validation: bool = False


def _header(headers: dict) -> None:
    require(headers.get("content-type", "").split(";")[0] == "application/json"
            and headers.get("cache-control") == "private, no-store"
            and headers.get("x-quantai-generated-contract") == VERSION,
            "generated local response contract headers mismatch")


def admit_schema(client, expected_schema_sha256: str) -> str:
    admit_local_client(client)
    expected = pin(expected_schema_sha256)
    status, raw, headers = send_local(client, "GET", OPENAPI, b"", {"accept": "application/json"})
    _header(headers)
    require(status == 200, "generated OpenAPI unavailable")
    document = _parse_json(raw, max_bytes=MAX_SCHEMA)
    require(digest(canonical(document)) == expected, "independently pinned generated OpenAPI mismatch")
    _validate_refs(document, document)
    require(document.get("info", {}).get("version") == VERSION and set(document.get("paths", {})) == {ROUTE},
            "unexpected generated OpenAPI routes/version")
    operation = document["paths"][ROUTE]
    require(set(operation) == {"post"} and operation["post"].get("operationId") == "generated_fixture_validation_v1",
            "unexpected generated OpenAPI operation")
    request = operation["post"]["requestBody"]["content"]["application/json"]["schema"]
    require(len(request.get("oneOf", [])) == 4 and request.get("discriminator", {}).get("propertyName") == "family",
            "unexpected generated request union")
    return expected


def _decode(text: str, expected_sha: str) -> bytes:
    try:
        value = base64.b64decode(text.encode("ascii"), validate=True)
    except (ValueError, UnicodeError):
        raise ValueError("invalid generated receipt encoding") from None
    require(base64.b64encode(value).decode("ascii") == text and digest(value) == pin(expected_sha),
            "generated receipt encoding or digest mismatch")
    return value


def execute_generated(client, fixtures: Path, family: str, expected_schema_sha256: str) -> VerifiedGeneratedValidation:
    schema = admit_schema(client, expected_schema_sha256)
    fixture = load_fixture(fixtures, family)
    request = request_for(fixture)
    body = canonical(request.model_dump(mode="json"))
    status, raw, headers = send_local(client, "POST", ROUTE, body, {
        "accept": "application/json", "content-type": "application/json",
    })
    _header(headers)
    require(status == 200, "generated validation request refused")
    payload = _parse_json(raw, max_bytes=MAX_OUTPUT)
    received = GeneratedResponse.model_validate(payload)
    local = expected_response(fixture)
    # Independently compute exact native/preflight/summary bytes from local
    # pinned generated inputs, not simply trust remote digests or JSON metrics.
    for field, hash_field in (
        ("native_receipt_base64", "native_receipt_sha256"), ("preflight_base64", "preflight_sha256"),
        ("redacted_summary_base64", "redacted_summary_sha256"),
    ):
        got = _decode(getattr(received, field), getattr(received, hash_field))
        wanted = _decode(getattr(local, field), getattr(local, hash_field))
        require(got == wanted, "generated API receipt differs from independent local replay")
    require(canonical(payload) == canonical(local.model_dump(mode="json")),
            "generated API unit/source/status or envelope mismatch")
    return VerifiedGeneratedValidation(
        received.family, received.units, received.native_status, schema,
        received.source_sha256, received.metadata_sha256, received.native_receipt_sha256,
        received.preflight_sha256, received.redacted_summary_sha256,
    )
