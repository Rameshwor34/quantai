"""Portable, versioned synthetic research recipe documents and local review.

The document intentionally contains normalized research inputs; exporting it
is explicit. Review and execution reports contain only aggregate metadata.
A digest binds the installed local contract but is not an authenticity signature.
"""
from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import parse_qsl, urlsplit

from quantai_api import __version__
from quantai_api.contract import CONTRACT_VERSION, canonical_json, contract_inventory
from quantai_api.offline_client import (
    CLIENT_VERSION,
    AdmittedContract,
    ClientContractError,
    RequestRecipe,
    _parse_json,
    admit_contract,
    build_recipe,
)
from quantai_api.resilience import MAX_RESPONSE_BYTES

DOCUMENT_VERSION = "quantai-recipe-document-v1"
MAX_DOCUMENT_BYTES = 32 * 1024
MAX_ENVELOPE_BYTES = 64 * 1024
_HEX = re.compile(r"[0-9a-f]{64}")
_REQUEST_ID = re.compile(r"[0-9a-f]{32}")
_SPEC_KEYS = {"method", "route", "path_params", "query", "body", "if_none_match"}


def local_contract() -> AdmittedContract:
    """Pin the installed application's own canonical OpenAPI bytes, without HTTP."""
    from quantai_api.main import app

    schema = app.openapi()
    raw = canonical_json(schema)
    return admit_contract(raw, contract_inventory(schema), expected_sha256=hashlib.sha256(raw).hexdigest())


def parse_document(raw: bytes, *, envelope: bool = False) -> dict:
    """Bounded strict UTF-8 object parsing, including duplicate key rejection."""
    return _parse_json(raw, max_bytes=MAX_ENVELOPE_BYTES if envelope else MAX_DOCUMENT_BYTES)


def _normalized_spec(recipe: RequestRecipe) -> dict:
    parts = urlsplit(recipe.target)
    query = dict(parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True))
    if recipe.method == "GET" and recipe.route == "/runs":
        for name in ("limit", "offset", "seed", "cost_bps"):
            if name in query:
                query[name] = int(query[name])
    return {
        "method": recipe.method, "route": recipe.route,
        "path_params": {"run_id": parts.path[len("/runs/"):]} if recipe.route == "/runs/{run_id}" else {},
        "query": query, "body": json.loads(recipe.body) if recipe.method == "POST" else None,
        "if_none_match": recipe.if_none_match,
    }


def _document(recipe: RequestRecipe) -> dict:
    result = {
        "version": DOCUMENT_VERSION, "api_version": __version__, "contract_version": CONTRACT_VERSION,
        "contract_sha256": recipe.contract_sha256, "recipe_sha256": recipe.recipe_sha256,
        "operation_id": recipe.operation_id, "request": _normalized_spec(recipe),
    }
    if len(canonical_json(result)) > MAX_DOCUMENT_BYTES:
        raise ClientContractError("portable recipe document exceeds size limit")
    return result


def draft_document(contract: AdmittedContract, spec: dict) -> dict:
    """Normalize only explicitly allowlisted spec fields; never accept credentials or URLs."""
    if (not isinstance(spec, dict) or not {"method", "route"} <= set(spec)
            or not set(spec) <= _SPEC_KEYS):
        raise ClientContractError("recipe specification contains missing or unsupported fields")
    recipe = build_recipe(
        contract, spec["method"], spec["route"], path_params=spec.get("path_params"), query=spec.get("query"),
        body=spec.get("body"), if_none_match=spec.get("if_none_match"),
    )
    return _document(recipe)


def import_document(contract: AdmittedContract, document: dict) -> RequestRecipe:
    """Fail closed on stale version, parameters, route or any mismatched fingerprint."""
    if not isinstance(document, dict) or set(document) != {
        "version", "api_version", "contract_version", "contract_sha256", "recipe_sha256", "operation_id", "request",
    }:
        raise ClientContractError("invalid portable recipe document fields")
    if (document["version"] != DOCUMENT_VERSION or document["api_version"] != __version__
            or document["contract_version"] != CONTRACT_VERSION or document["contract_sha256"] != contract.schema_sha256):
        raise ClientContractError("portable recipe is incompatible with installed contract")
    spec = document["request"]
    if not isinstance(spec, dict) or set(spec) != _SPEC_KEYS:
        raise ClientContractError("portable recipe has noncanonical specification")
    recipe = build_recipe(
        contract, spec["method"], spec["route"], path_params=spec["path_params"], query=spec["query"],
        body=spec["body"], if_none_match=spec["if_none_match"],
    )
    # Compare canonical bytes rather than Python loose numeric equality.
    if canonical_json(_document(recipe)) != canonical_json(document):
        raise ClientContractError("portable recipe normalization or fingerprint mismatch")
    return recipe


def review_document(contract: AdmittedContract, document: dict) -> dict:
    recipe = import_document(contract, document)
    return {
        "version": DOCUMENT_VERSION, "api_version": contract.api_version, "contract_version": CONTRACT_VERSION,
        "contract_sha256": recipe.contract_sha256, "recipe_sha256": recipe.recipe_sha256,
        "method": recipe.method, "route_template": recipe.route, "operation_id": recipe.operation_id,
        "request_body_bytes": len(recipe.body), "request_body_sha256": hashlib.sha256(recipe.body).hexdigest(),
        "conditional_snapshot": recipe.if_none_match is not None, "validated": True, "executed": False,
        "scope": "Dry-run only. Explicit recipe export contains synthetic inputs; no credentials, network or raw response.",
    }


def conditional_document(contract: AdmittedContract, document: dict, receipt: dict) -> dict:
    """Revalidate a prior 200 snapshot receipt before constructing a conditional GET.

    A portable receipt is not signed and cannot prove an earlier request took
    place; the local server will independently verify the ETag on execution.
    """
    old = import_document(contract, document)
    if not isinstance(receipt, dict) or set(receipt) != {
        "version", "api_version", "contract_version", "contract_sha256", "recipe_sha256", "method",
        "route_template", "operation_id", "request_body_sha256", "request_body_bytes", "status_code",
        "request_id", "response_sha256", "response_bytes", "etag", "provenance", "scope",
    }:
        raise ClientContractError("invalid aggregate receipt")
    binding = {
        "version": CLIENT_VERSION, "api_version": contract.api_version, "contract_version": CONTRACT_VERSION,
        "contract_sha256": old.contract_sha256, "recipe_sha256": old.recipe_sha256, "method": old.method,
        "route_template": old.route, "operation_id": old.operation_id,
        "request_body_sha256": hashlib.sha256(old.body).hexdigest(), "request_body_bytes": len(old.body),
        "status_code": 200,
    }
    if old.method != "GET" or any(type(receipt[k]) is not type(v) or receipt[k] != v for k, v in binding.items()):
        raise ClientContractError("receipt does not bind to this successful GET recipe")
    digest = receipt["response_sha256"]
    size = receipt["response_bytes"]
    if (not isinstance(digest, str) or not _HEX.fullmatch(digest) or receipt["etag"] != '"' + digest + '"'
            or receipt["provenance"] != {"representation_sha256": digest}
            or not isinstance(receipt["request_id"], str) or not _REQUEST_ID.fullmatch(receipt["request_id"])
            or type(size) is not int or not 0 < size <= MAX_RESPONSE_BYTES):
        raise ClientContractError("receipt snapshot metadata mismatch")
    return draft_document(contract, _normalized_spec(old) | {"if_none_match": receipt["etag"]})
