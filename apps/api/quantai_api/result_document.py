"""Aggregate result documents, receipt lineage and metadata-only comparisons.

A digest validates canonical document integrity and binding, not authenticity:
without the actual response bytes, a receipt cannot prove execution or results.
"""
from __future__ import annotations

import hashlib
import json
import re

from quantai_api import __version__, schemas
from quantai_api.contract import CONTRACT_VERSION, canonical_json
from quantai_api.offline_client import (
    _PINNED,
    _SNAPSHOTS,
    CLIENT_VERSION,
    AdmittedContract,
    ClientContractError,
    RequestRecipe,
    _parse_json,
)
from quantai_api.recipe_document import import_document, review_document
from quantai_api.resilience import MAX_RESPONSE_BYTES
from quantai_api.semantic_recipe import effective_fingerprint
from quantai_api.store import SYNTHETIC_PANEL_SHA256

RESULT_VERSION = "quantai-aggregate-result-v1"
DIFF_VERSION = "quantai-aggregate-comparison-v1"
EFFECTIVE_DIFF_VERSION = "quantai-effective-result-comparison-v1"
BUNDLE_VERSION = "quantai-opt-in-proof-bundle-v1"
MAX_RESULT_ENVELOPE_BYTES = 192 * 1024
_HEX = re.compile(r"[0-9a-f]{64}")
_ID = re.compile(r"[0-9a-f]{32}")
_EMPTY_SHA = hashlib.sha256(b"").hexdigest()
_RECEIPT_SCOPE = "Offline integrity and local protocol receipt only; excludes credentials, raw data and user query values."
_LIMITATION = (
    "Aggregate metadata only. No raw response retained. Digests do not prove response bytes, "
    "authenticity, actual execution, financial outcomes or numeric model results."
)


def _sha(value: dict | bytes) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else canonical_json(value)).hexdigest()


def parse_result_envelope(raw: bytes) -> dict:
    return _parse_json(raw, max_bytes=MAX_RESULT_ENVELOPE_BYTES)


def _digest(value) -> str:
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        raise ClientContractError("invalid receipt digest")
    return value


def _provenance(recipe: RequestRecipe, receipt: dict) -> dict:
    status = receipt["status_code"]
    if status not in (200, 304):
        return {}
    if recipe.method == "GET" and recipe.route in _SNAPSHOTS:
        etag = receipt["etag"]
        if not isinstance(etag, str) or not re.fullmatch(r'"[0-9a-f]{64}"', etag):
            raise ClientContractError("missing snapshot ETag")
        digest = etag[1:-1]
        if status == 200 and (digest != receipt["response_sha256"] or etag == recipe.if_none_match):
            raise ClientContractError("snapshot response digest or conditional ETag mismatch")
        if status == 304 and etag != recipe.if_none_match:
            raise ClientContractError("conditional ETag does not match recipe")
        if recipe.route == "/contract/schema" and digest != recipe.contract_sha256:
            raise ClientContractError("schema receipt digest does not match admitted contract")
        return {"representation_sha256": digest}
    if status == 304 or receipt["etag"] is not None:
        raise ClientContractError("unexpected conditional metadata")
    if recipe.route in _PINNED:
        key = json.loads(recipe.body)["returns_set"]
        return {"synthetic_panel_sha256": SYNTHETIC_PANEL_SHA256[key]}
    if recipe.route in ("/mine/economics", "/mine/economics/compare", "/mine/economics/export"):
        from quantai.mine.economic import synthetic_reward_witness

        model = schemas.MineEconomicRequest if recipe.route == "/mine/economics" else schemas.MinePairedEconomicRequest
        request = model.model_validate(json.loads(recipe.body))
        matrix = synthetic_reward_witness(**request.witness.model_dump(exclude={"start"}))
        digest = _sha(matrix.astype("<f8").tobytes(order="C"))
        expected = {"declared_reward_matrix_sha256": digest}
        if recipe.route != "/mine/economics":
            expected["configuration_sha256"] = _sha(canonical_json(request.model_dump()))
        return expected
    return {}


def validate_receipt(contract: AdmittedContract, document: dict, receipt: dict) -> RequestRecipe:
    """Validate exact receipt schema and independently check available evidence pins."""
    recipe = import_document(contract, document)
    if not isinstance(receipt, dict) or set(receipt) != {
        "version", "api_version", "contract_version", "contract_sha256", "recipe_sha256", "method",
        "route_template", "operation_id", "request_body_sha256", "request_body_bytes", "status_code",
        "request_id", "response_sha256", "response_bytes", "etag", "provenance", "scope",
    }:
        raise ClientContractError("invalid aggregate receipt fields")
    binding = {
        "version": CLIENT_VERSION, "api_version": __version__, "contract_version": CONTRACT_VERSION,
        "contract_sha256": recipe.contract_sha256, "recipe_sha256": recipe.recipe_sha256,
        "method": recipe.method, "route_template": recipe.route, "operation_id": recipe.operation_id,
        "request_body_sha256": _sha(recipe.body), "request_body_bytes": len(recipe.body), "scope": _RECEIPT_SCOPE,
    }
    if any(type(receipt[k]) is not type(v) or receipt[k] != v for k, v in binding.items()):
        raise ClientContractError("receipt does not bind to reviewed recipe")
    status, size = receipt["status_code"], receipt["response_bytes"]
    if type(status) is not int or not (status in (200, 304) or 400 <= status <= 599):
        raise ClientContractError("unsupported receipt status")
    if type(size) is not int or not 0 <= size <= MAX_RESPONSE_BYTES:
        raise ClientContractError("receipt byte count outside bounds")
    if not isinstance(receipt["request_id"], str) or not _ID.fullmatch(receipt["request_id"]):
        raise ClientContractError("invalid server request ID")
    sha = _digest(receipt["response_sha256"])
    if status == 304 and (size != 0 or sha != _EMPTY_SHA):
        raise ClientContractError("304 receipt must represent an empty body")
    if status != 304 and (size == 0 or sha == _EMPTY_SHA):
        raise ClientContractError("successful/error receipt must declare a nonempty body")
    if status >= 400 and receipt["etag"] is not None:
        raise ClientContractError("error receipt cannot have an ETag")
    actual = receipt["provenance"]
    expected = _provenance(recipe, receipt)
    if not isinstance(actual, dict) or actual != expected:
        raise ClientContractError("receipt provenance is incompatible with reviewed recipe")
    return recipe


def _semantic_identity(recipe: RequestRecipe) -> str:
    return _sha({
        "method": recipe.method, "route": recipe.route, "target": recipe.target,
        "request_body_sha256": _sha(recipe.body), "contract_sha256": recipe.contract_sha256,
        "operation_id": recipe.operation_id,
    })


def aggregate_result(contract: AdmittedContract, document: dict, receipt: dict, *,
                     parent_document: dict | None = None, parent_result: dict | None = None) -> dict:
    recipe = validate_receipt(contract, document, receipt)
    semantic = _semantic_identity(recipe)
    lineage = None
    effective = None
    status = receipt["status_code"]
    if recipe.if_none_match is not None and status in (200, 304):
        if parent_document is None or parent_result is None:
            raise ClientContractError("conditional successful result requires prior unconditional snapshot")
        prior_recipe = import_document(contract, parent_document)
        if prior_recipe.if_none_match is not None or _semantic_identity(prior_recipe) != semantic:
            raise ClientContractError("conditional lineage must use the same unconditional recipe")
        prior = verify_result(contract, parent_document, parent_result)
        previous_receipt = prior["receipt"]
        if previous_receipt["status_code"] != 200 or previous_receipt["etag"] != recipe.if_none_match:
            raise ClientContractError("conditional lineage requires matching prior 200 ETag")
        if previous_receipt["request_id"] == receipt["request_id"]:
            raise ClientContractError("conditional replay must carry a fresh request ID")
        lineage = {
            "parent_result_sha256": prior["result_sha256"], "parent_recipe_sha256": prior_recipe.recipe_sha256,
            "parent_representation_sha256": previous_receipt["response_sha256"],
            "parent_representation_bytes": previous_receipt["response_bytes"],
        }
        if status == 304:
            effective = {"sha256": previous_receipt["response_sha256"], "bytes": previous_receipt["response_bytes"],
                         "source": "prior_200_receipt"}
    elif parent_document is not None or parent_result is not None:
        raise ClientContractError("parent lineage supplied for an unrelated result")
    if status == 200:
        effective = {"sha256": receipt["response_sha256"], "bytes": receipt["response_bytes"],
                     "source": "declared_200_body"}
    result = {
        "version": RESULT_VERSION, "contract_sha256": recipe.contract_sha256,
        "review_sha256": _sha(review_document(contract, document)),
        "semantic_recipe_sha256": semantic, "receipt": json.loads(canonical_json(receipt)),
        "receipt_sha256": _sha(receipt), "lineage": lineage, "effective_representation": effective,
        "scope": _LIMITATION,
    }
    return result | {"result_sha256": _sha(result)}


def verify_result(contract: AdmittedContract, document: dict, result: dict, *,
                  parent_document: dict | None = None, parent_result: dict | None = None) -> dict:
    if not isinstance(result, dict) or result.get("version") != RESULT_VERSION or "receipt" not in result:
        raise ClientContractError("unsupported aggregate result document")
    rebuilt = aggregate_result(contract, document, result["receipt"], parent_document=parent_document,
                               parent_result=parent_result)
    if canonical_json(rebuilt) != canonical_json(result):
        raise ClientContractError("aggregate result digest or metadata mismatch")
    return rebuilt


def _entry(contract: AdmittedContract, entry: dict) -> dict:
    if not isinstance(entry, dict) or set(entry) not in ({"document", "result"},
                                                        {"document", "result", "parent_document", "parent_result"}):
        raise ClientContractError("result proof entry has unsupported fields")
    return verify_result(contract, entry["document"], entry["result"], parent_document=entry.get("parent_document"),
                         parent_result=entry.get("parent_result"))


def compare_results(contract: AdmittedContract, left: dict, right: dict) -> dict:
    """Compare only metadata for identical semantic recipes and compatible evidence."""
    a, b = _entry(contract, left), _entry(contract, right)
    if a["semantic_recipe_sha256"] != b["semantic_recipe_sha256"] or a["contract_sha256"] != b["contract_sha256"]:
        raise ClientContractError("incompatible research recipes")
    return _compare_verified(a, b, a["semantic_recipe_sha256"])


def compare_equivalent_results(contract: AdmittedContract, left: dict, right: dict) -> dict:
    """Opt-in comparison of independently verified receipts with normalized effective inputs."""
    a, b = _entry(contract, left), _entry(contract, right)
    ar, br = import_document(contract, left["document"]), import_document(contract, right["document"])
    effective = effective_fingerprint(ar)
    if effective != effective_fingerprint(br):
        raise ClientContractError("different effective research inputs")
    report = _compare_verified(a, b, effective, normalized=True)
    return report


def _compare_verified(a: dict, b: dict, semantic: str, *, normalized: bool = False) -> dict:
    if a["effective_representation"] is None or b["effective_representation"] is None:
        raise ClientContractError("cannot compare unavailable result representations")
    ar, br = a["receipt"], b["receipt"]
    ap = {k: v for k, v in ar["provenance"].items() if k != "representation_sha256"}
    bp = {k: v for k, v in br["provenance"].items() if k != "representation_sha256"}
    if ap != bp:
        raise ClientContractError("incompatible result evidence provenance")
    ae, be = a["effective_representation"], b["effective_representation"]
    match = ae["sha256"] == be["sha256"]
    if match and ae["bytes"] != be["bytes"]:
        raise ClientContractError("equal digest with incompatible declared representation size")
    report = {
        "version": EFFECTIVE_DIFF_VERSION if normalized else DIFF_VERSION, "contract_sha256": a["contract_sha256"],
        "semantic_recipe_sha256": semantic,
        "left_result_sha256": a["result_sha256"], "right_result_sha256": b["result_sha256"],
        "method": ar["method"], "route_template": ar["route_template"],
        "status_codes": [ar["status_code"], br["status_code"]],
        "distinct_reported_request_ids": ar["request_id"] != br["request_id"],
        "same_result_digest": a["result_sha256"] == b["result_sha256"],
        "evidence_provenance": ap,
        "evidence_provenance_status": "compatible_reported_input_pins" if ap else "no_independent_evidence_pin_reported",
        "representation_digest_match": match,
        "representation_bytes": [ae["bytes"], be["bytes"]],
        "representation_byte_delta_right_minus_left": be["bytes"] - ae["bytes"],
        "transmitted_bytes": [ar["response_bytes"], br["response_bytes"]],
        "transmitted_byte_delta_right_minus_left": br["response_bytes"] - ar["response_bytes"],
        "numeric_outcome_comparison_available": False,
        "scope": _LIMITATION,
    }
    if normalized:
        report["scope"] = _LIMITATION + " Effective declared inputs normalized; exact recipe identities remain independent."
        report["exact_recipe_digests"] = [ar["recipe_sha256"], br["recipe_sha256"]]
        report["effective_recipe_sha256"] = report.pop("semantic_recipe_sha256")
    return report | {"comparison_sha256": _sha(report)}


def proof_bundle(contract: AdmittedContract, entry: dict) -> dict:
    """Opt-in portable settings + aggregate result; no raw response or credentials."""
    _entry(contract, entry)
    payload = {
        "version": BUNDLE_VERSION, "entry": json.loads(canonical_json(entry)),
        "scope": "Explicit synthetic request settings included; no raw response. " + _LIMITATION,
    }
    bundled = payload | {"bundle_sha256": _sha(payload)}
    if len(canonical_json(bundled)) > MAX_RESULT_ENVELOPE_BYTES:
        raise ClientContractError("proof bundle exceeds size limit")
    return bundled


def verify_proof_bundle(contract: AdmittedContract, bundle: dict) -> dict:
    if not isinstance(bundle, dict) or bundle.get("version") != BUNDLE_VERSION or "entry" not in bundle:
        raise ClientContractError("unsupported proof bundle")
    expected = proof_bundle(contract, bundle["entry"])
    if canonical_json(expected) != canonical_json(bundle):
        raise ClientContractError("proof bundle digest or metadata mismatch")
    return _entry(contract, bundle["entry"])
