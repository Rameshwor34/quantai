"""Offline, contract-bound research request recipes and local response receipts.

No networking, credential handling, trading or automatic retries. The optional
execution helper accepts only a local FastAPI TestClient.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from pydantic import Field, StrictInt, ValidationError

from quantai_api import __version__, schemas
from quantai_api.contract import CONTRACT_VERSION, canonical_json, contract_inventory
from quantai_api.local_transport import LocalTransportError, admit_local_client, send_local
from quantai_api.resilience import (
    MAX_QUERY_BYTES,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    _error_code,
    _strict_json,
)
from quantai_api.store import RUN_ID_RE, SYNTHETIC_PANEL_SHA256

CLIENT_VERSION = "offline-research-client-v1"
MAX_SCHEMA_BYTES = 256 * 1024
_HEX = re.compile(r"[0-9a-f]{64}")
_REQUEST_ID = re.compile(r"[0-9a-f]{32}")

_POSTS = {
    "/runs": schemas.RunRequest, "/portfolio/optimise": schemas.PortfolioRequest,
    "/mine/simulate": schemas.MineRequest, "/portfolio/forecast": schemas.ForecastRequest,
    "/portfolio/forecast/bootstrap": schemas.ForecastBootstrapRequest,
    "/portfolio/drawdowns": schemas.DrawdownRequest, "/portfolio/forecast/export": schemas.ForecastRequest,
    "/mine/operating-cost": schemas.MineOperatingRequest, "/mine/sensitivity": schemas.MineSensitivityRequest,
    "/portfolio/tail-compare": schemas.TailComparisonRequest, "/portfolio/coverage-stress": schemas.CoverageStressRequest,
    "/execution/capacity": schemas.ExecutionCapacityRequest, "/mine/economics": schemas.MineEconomicRequest,
    "/mine/economics/compare": schemas.MinePairedEconomicRequest,
    "/mine/economics/export": schemas.MinePairedEconomicRequest,
}
_SNAPSHOTS = frozenset({
    "/contract", "/contract/schema", "/capabilities", "/runs", "/runs/{run_id}", "/runs/compare",
    "/evidence/provenance", "/portfolio/returns-sets", "/btcx/metrics", "/hypotheses", "/readings",
})
_GETS = _SNAPSHOTS | {"/health", "/health/live", "/health/dependencies"}
_CSV = frozenset({"/portfolio/forecast/export", "/mine/economics/export"})
_PINNED = frozenset({"/portfolio/forecast", "/portfolio/forecast/bootstrap", "/portfolio/drawdowns",
                     "/portfolio/forecast/export", "/portfolio/tail-compare", "/portfolio/coverage-stress",
                     "/execution/capacity"})


class ClientContractError(ValueError):
    """Unadmitted contract, recipe or response; messages never contain raw payloads."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _object_pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ClientContractError("duplicate JSON field")
        out[key] = value
    return out


def _reject_constant(_):
    raise ClientContractError("non-finite JSON number")


def _parse_json(raw: bytes, *, max_bytes: int) -> dict:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= max_bytes:
        raise ClientContractError("JSON representation outside size limit")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object_pairs, parse_constant=_reject_constant)
        if not isinstance(value, dict):
            raise ClientContractError("expected JSON object")
        # Also rejects exponent overflow and non-serializable values.
        canonical_json(value)
        stack = [(value, 0)]
        count = 0
        while stack:
            node, depth = stack.pop()
            count += 1
            if count > 500_000 or depth > 64:
                raise ClientContractError("response or schema structure exceeds limit")
            if isinstance(node, dict):
                stack.extend((k, depth + 1) for k in node)
                stack.extend((v, depth + 1) for v in node.values())
            elif isinstance(node, list):
                stack.extend((v, depth + 1) for v in node)
            elif isinstance(node, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in node):
                raise ClientContractError("invalid Unicode representation")
        return value
    except (ValueError, TypeError, RecursionError, UnicodeError, OverflowError):
        raise ClientContractError("invalid bounded JSON representation") from None


@dataclass(frozen=True)
class AdmittedContract:
    api_version: str
    schema_sha256: str
    operation_ids: tuple[tuple[str, str, str], ...]

    def operation_id(self, method: str, route: str) -> str:
        for m, r, identity in self.operation_ids:
            if (m, r) == (method, route):
                return identity
        raise ClientContractError("route not admitted by contract")


def admit_contract(schema_bytes: bytes, inventory: dict, *, expected_sha256: str,
                   expected_api_version: str = __version__) -> AdmittedContract:
    """Caller pins a trusted digest independently; matching bytes do not confer authenticity."""
    if not isinstance(expected_sha256, str) or not _HEX.fullmatch(expected_sha256):
        raise ClientContractError("a trusted SHA-256 pin is required")
    schema = _parse_json(schema_bytes, max_bytes=MAX_SCHEMA_BYTES)
    if _sha(schema_bytes) != expected_sha256 or canonical_json(schema) != schema_bytes:
        raise ClientContractError("contract digest or canonical encoding mismatch")
    if expected_api_version != __version__:
        raise ClientContractError("unsupported API version")
    try:
        computed = contract_inventory(schema)
        if (computed != inventory or computed["contract_version"] != CONTRACT_VERSION
                or computed["api_version"] != expected_api_version or computed["openapi_version"] != "3.1.0"):
            raise ClientContractError("inventory or version mismatch")
        operations = []
        for route in sorted(_GETS | _POSTS.keys()):
            methods = (["GET"] if route in _GETS else []) + (["POST"] if route in _POSTS else [])
            for method in methods:
                op = schema["paths"][route][method.lower()]
                if method == "POST":
                    ref = op["requestBody"]["content"]["application/json"]["schema"]["$ref"]
                    if ref != "#/components/schemas/" + _POSTS[route].__name__:
                        raise ClientContractError("request model reference mismatch")
                else:
                    declared = {p["name"] for p in op.get("parameters", [])}
                    expected = ({"run_id"} if route == "/runs/{run_id}" else
                                set(RunQuery.model_fields) if route == "/runs" else
                                {"left", "right"} if route == "/runs/compare" else set())
                    if declared != expected:
                        raise ClientContractError("query/path contract mismatch")
                if not re.fullmatch(r"[A-Za-z0-9_]{1,128}", op["operationId"]):
                    raise ClientContractError("invalid operation ID")
                operations.append((method, route, op["operationId"]))
    except (KeyError, TypeError, ValueError, RuntimeError, AttributeError, RecursionError):
        raise ClientContractError("unsupported or inconsistent local API contract") from None
    return AdmittedContract(expected_api_version, expected_sha256, tuple(operations))


class RunQuery(schemas.RequestModel):
    universe: schemas.Universe | None = None
    model: schemas.ModelName | None = None
    splitter: schemas.SplitterName | None = None
    cost_bps: Literal[0, 5, 10, 20] | None = None
    seed: Literal[42, 43, 44] | None = None
    offset: StrictInt | None = Field(default=None, ge=0, le=100_000)
    limit: StrictInt | None = Field(default=None, ge=1, le=100)


@dataclass(frozen=True)
class RequestRecipe:
    method: str
    route: str
    operation_id: str
    target: str = field(repr=False)
    body: bytes = field(repr=False)
    contract_sha256: str
    recipe_sha256: str
    if_none_match: str | None = None

    @property
    def headers(self) -> dict:
        result = {"Accept": "text/csv" if self.route in _CSV else "application/json"}
        if self.method == "POST":
            result["Content-Type"] = "application/json"
        if self.if_none_match is not None:
            result["If-None-Match"] = self.if_none_match
        return result


def _run_id(value) -> str:
    if not isinstance(value, str) or not RUN_ID_RE.fullmatch(value):
        raise ClientContractError("invalid run identifier")
    return value


def build_recipe(contract: AdmittedContract, method: str, route: str, *, path_params: dict | None = None,
                 query: dict | None = None, body: dict | None = None, if_none_match: str | None = None) -> RequestRecipe:
    """Allowlisted canonical paths only; no host, credentials, raw URLs or arbitrary headers."""
    if (method not in ("GET", "POST") or not isinstance(route, str)
            or route not in (_GETS if method == "GET" else _POSTS)):
        raise ClientContractError("unsupported operation")
    if contract.api_version != __version__ or not _HEX.fullmatch(contract.schema_sha256):
        raise ClientContractError("invalid admitted contract")
    identity = contract.operation_id(method, route)
    if not re.fullmatch(r"[A-Za-z0-9_]{1,128}", identity):
        raise ClientContractError("invalid operation ID")
    params = {} if path_params is None else path_params
    query = {} if query is None else query
    if not isinstance(params, dict) or not isinstance(query, dict):
        raise ClientContractError("path/query parameters must be objects")
    target = route
    if route == "/runs/{run_id}" and method == "GET":
        if set(params) != {"run_id"}:
            raise ClientContractError("run identifier required")
        target = route.replace("{run_id}", quote(_run_id(params["run_id"]), safe=""))
    elif params:
        raise ClientContractError("unexpected path parameters")
    if method == "GET":
        if body is not None:
            raise ClientContractError("GET recipe cannot carry a body")
        raw = b""
        if route == "/runs":
            try:
                if any(type(query[k]) is not int for k in ("seed", "cost_bps") if k in query):
                    raise ClientContractError("seed and cost_bps require integers")
                query = RunQuery.model_validate(query).model_dump(exclude_none=True)
            except (ValidationError, TypeError, ValueError):
                raise ClientContractError("invalid catalogue query") from None
        elif route == "/runs/compare":
            if set(query) != {"left", "right"}:
                raise ClientContractError("comparison needs exactly two run identifiers")
            query = {k: _run_id(query[k]) for k in ("left", "right")}
        elif query:
            raise ClientContractError("unexpected query parameters")
        if query:
            encoded = urlencode(sorted(query.items()), quote_via=quote, safe="")
            if len(encoded.encode("ascii")) > MAX_QUERY_BYTES:
                raise ClientContractError("query exceeds size limit")
            target += "?" + encoded
    else:
        if query or not isinstance(body, dict) or route not in _POSTS:
            raise ClientContractError("POST requires a JSON object without query parameters")
        try:
            # Bound the input before building Pydantic models. Roundtrip strict
            # JSON to isolate mutable caller input and reject unsupported values.
            stack = [(body, 0)]
            count = 0
            while stack:
                v, depth = stack.pop()
                count += 1
                if depth > 16 or count > 2048:
                    raise ClientContractError("request structure exceeds limit")
                if isinstance(v, dict):
                    if not all(isinstance(k, str) for k in v):
                        raise ClientContractError("JSON object keys must be strings")
                    stack.extend((item, depth + 1) for item in v.values())
                elif isinstance(v, list):
                    stack.extend((item, depth + 1) for item in v)
                elif v is not None and type(v) not in (str, bool, int, float):
                    raise ClientContractError("request must contain native JSON values")
            encoded = canonical_json(body)
            if len(encoded) > MAX_REQUEST_BYTES:
                raise ClientContractError("request body exceeds size limit")
            _strict_json(encoded)
            model = _POSTS[route].model_validate(json.loads(encoded))
            raw = canonical_json(model.model_dump(mode="json", exclude_unset=True))
            if len(raw) > MAX_REQUEST_BYTES:
                raise ClientContractError("normalized request exceeds size limit")
            _strict_json(raw)
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise ClientContractError("invalid research request body") from None
    if if_none_match is not None and (method != "GET" or route not in _SNAPSHOTS
                                     or not isinstance(if_none_match, str)
                                     or not re.fullmatch(r'"[0-9a-f]{64}"', if_none_match)):
        raise ClientContractError("conditional request requires a strong snapshot ETag")
    fingerprint = _sha(canonical_json({
        "method": method, "target": target, "body_sha256": _sha(raw), "contract_sha256": contract.schema_sha256,
        "if_none_match": if_none_match,
    }))
    return RequestRecipe(method, route, identity, target, raw, contract.schema_sha256, fingerprint, if_none_match)


@dataclass(frozen=True)
class VerifiedResponse:
    recipe_sha256: str
    status_code: int
    request_id: str
    etag: str | None
    body_sha256: str
    body_bytes: int
    provenance: tuple[tuple[str, str], ...]
    retry_after_seconds: int | None = None


def _digest_value(value) -> str:
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        raise ClientContractError("invalid evidence digest")
    return value


def _csv_row(raw: bytes) -> dict:
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8")), strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)):
            raise ClientContractError("duplicate aggregate CSV fields")
        rows = list(reader)
        if len(rows) != 1 or None in rows[0] or any(v is None for v in rows[0].values()):
            raise ClientContractError("expected one aggregate CSV row")
        return rows[0]
    except (csv.Error, UnicodeError):
        raise ClientContractError("invalid aggregate CSV") from None


def _assert_recipe(recipe: RequestRecipe) -> None:
    # Frozen dataclasses are still constructible by callers. Recover and
    # normalize the request to prevent a hand-built recipe bypassing allowlists.
    try:
        if not isinstance(recipe, RequestRecipe) or not recipe.target.startswith("/") or recipe.target.startswith("//"):
            raise ClientContractError("invalid local target")
        parts = urlsplit(recipe.target)
        if parts.scheme or parts.netloc or parts.fragment or "\\" in recipe.target or "#" in recipe.target:
            raise ClientContractError("invalid local target")
        params = {}
        if recipe.route == "/runs/{run_id}":
            if not parts.path.startswith("/runs/"):
                raise ClientContractError("invalid run target")
            params = {"run_id": parts.path[len("/runs/"):]}
        elif parts.path != recipe.route:
            raise ClientContractError("route target mismatch")
        pairs = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=32)
        query = dict(pairs)
        if len(query) != len(pairs):
            raise ClientContractError("duplicate query")
        if recipe.route == "/runs" and recipe.method == "GET":
            for key in ("limit", "offset", "seed", "cost_bps"):
                if key in query:
                    query[key] = int(query[key])
        model = AdmittedContract(__version__, recipe.contract_sha256, ((recipe.method, recipe.route, recipe.operation_id),))
        rebuilt = build_recipe(model, recipe.method, recipe.route, path_params=params, query=query,
                               body=json.loads(recipe.body) if recipe.method == "POST" else None,
                               if_none_match=recipe.if_none_match)
        if rebuilt != recipe:
            raise ClientContractError("recipe normalization or fingerprint mismatch")
    except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
        raise ClientContractError("invalid or modified request recipe") from None


def validate_response(recipe: RequestRecipe, *, status: int, headers: dict, body: bytes) -> VerifiedResponse:
    """Validate local protocol/provenance; untyped model result quality is not certified."""
    _assert_recipe(recipe)
    if type(status) is not int or not isinstance(headers, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in headers.items()
    ):
        raise ClientContractError("invalid response metadata")
    if not isinstance(body, bytes) or len(body) > MAX_RESPONSE_BYTES:
        raise ClientContractError("response outside size limit")
    h = {k.lower(): v for k, v in headers.items()}
    if len(h) != len(headers):
        raise ClientContractError("duplicate response headers")
    if h.get("x-quantai-api-version") != __version__ or h.get("x-quantai-contract-version") != CONTRACT_VERSION:
        raise ClientContractError("response version mismatch")
    request_id = h.get("x-request-id", "")
    if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
        raise ClientContractError("missing or malformed server request ID")
    content_length = h.get("content-length")
    if status != 304 and content_length is not None and (not content_length.isdigit()
            or len(content_length) > 20 or int(content_length) != len(body)):
        raise ClientContractError("response content length mismatch")
    etag = h.get("etag")
    provenance = {}
    retry = None
    if status in (200, 304) and recipe.route in _SNAPSHOTS and recipe.method == "GET":
        if not isinstance(etag, str) or not re.fullmatch(r'"[0-9a-f]{64}"', etag):
            raise ClientContractError("missing or malformed snapshot validator")
        if h.get("x-quantai-representation-sha256") != etag[1:-1] or h.get("cache-control") != "public, no-cache":
            raise ClientContractError("snapshot provenance or cache directive mismatch")
        if status == 304:
            if body or recipe.if_none_match != etag:
                raise ClientContractError("invalid conditional snapshot response")
        elif _sha(body) != etag[1:-1]:
            raise ClientContractError("snapshot bytes do not match ETag")
        if recipe.route == "/contract/schema" and etag[1:-1] != recipe.contract_sha256:
            raise ClientContractError("server schema digest differs from admitted contract")
        provenance["representation_sha256"] = etag[1:-1]
    elif status == 304:
        raise ClientContractError("unexpected conditional response")
    elif h.get("cache-control") != "private, no-store" or etag or h.get("x-quantai-representation-sha256"):
        raise ClientContractError("non-snapshot response is not private/no-store")
    if status == 200:
        content_type = h.get("content-type", "").split(";", 1)[0]
        if recipe.route in _CSV:
            if content_type != "text/csv":
                raise ClientContractError("unexpected aggregate export format")
            data = _csv_row(body)
        else:
            if content_type != "application/json":
                raise ClientContractError("unexpected JSON response format")
            data = _parse_json(body, max_bytes=MAX_RESPONSE_BYTES)
        if recipe.route == "/contract" and (data.get("canonical_schema_sha256") != recipe.contract_sha256
                                               or data.get("contract_version") != CONTRACT_VERSION):
            raise ClientContractError("server inventory differs from admitted contract")
        if recipe.route in _PINNED and recipe.method == "POST":
            req = json.loads(recipe.body)
            basis = data if recipe.route in _CSV or recipe.route == "/execution/capacity" else data.get("basis", {})
            if (not isinstance(basis, dict) or not (basis.get("synthetic") is True or basis.get("synthetic") == "True")
                    or basis.get("canonical_json_sha256") != SYNTHETIC_PANEL_SHA256[req["returns_set"]]):
                raise ClientContractError("synthetic panel provenance mismatch")
            provenance["synthetic_panel_sha256"] = basis["canonical_json_sha256"]
        if recipe.route in ("/mine/economics", "/mine/economics/compare", "/mine/economics/export"):
            basis = data if recipe.route in _CSV else data.get("basis", {})
            if not isinstance(basis, dict) or not (basis.get("synthetic") is True or basis.get("synthetic") == "True"):
                raise ClientContractError("economic witness must be synthetic")
            provenance["declared_reward_matrix_sha256"] = _digest_value(basis.get("reward_matrix_sha256_f64le_c_order"))
            if recipe.route != "/mine/economics":
                req = schemas.MinePairedEconomicRequest.model_validate(json.loads(recipe.body))
                expected = _sha(canonical_json(req.model_dump()))
                if basis.get("configuration_sha256") != expected:
                    raise ClientContractError("economic configuration digest mismatch")
                provenance["configuration_sha256"] = expected
    elif 400 <= status <= 599:
        _parse_json(body, max_bytes=MAX_RESPONSE_BYTES)
        if h.get("x-quantai-error-code") != _error_code(status).decode("ascii"):
            raise ClientContractError("missing structured error code")
        if status in (429, 503):
            delay = h.get("retry-after", "1")
            if isinstance(delay, str) and delay.isdigit() and len(delay) <= 2 and 0 <= int(delay) <= 30:
                retry = int(delay)
    elif status != 304:
        raise ClientContractError("unexpected response status")
    return VerifiedResponse(recipe.recipe_sha256, status, request_id, etag, _sha(body), len(body), tuple(sorted(provenance.items())), retry)


def retry_advice(recipe: RequestRecipe, response: VerifiedResponse, *, attempt: int) -> dict:
    """Advice only: maximum two total attempts; no automatic call or server idempotency claim."""
    _assert_recipe(recipe)
    if response.recipe_sha256 != recipe.recipe_sha256:
        raise ClientContractError("response belongs to a different recipe")
    if type(attempt) is not int or not 1 <= attempt <= 2:
        raise ClientContractError("attempt must be 1 or 2")
    allowed = attempt < 2 and response.status_code in (429, 503) and response.retry_after_seconds is not None
    return {
        "retry_permitted": allowed, "delay_seconds": response.retry_after_seconds if allowed else None,
        "next_attempt": attempt + 1 if allowed else None, "recipe_sha256": recipe.recipe_sha256,
        "scope": "Read-only research recipe; caller must choose retry. No server idempotency or stable evidence vintage guarantee.",
    }


def response_receipt(recipe: RequestRecipe, response: VerifiedResponse) -> dict:
    """Aggregate receipt: no query values, request body, credentials, or raw response."""
    _assert_recipe(recipe)
    if response.recipe_sha256 != recipe.recipe_sha256:
        raise ClientContractError("response belongs to a different recipe")
    return {
        "version": CLIENT_VERSION, "api_version": __version__, "contract_version": CONTRACT_VERSION,
        "contract_sha256": recipe.contract_sha256, "recipe_sha256": recipe.recipe_sha256,
        "method": recipe.method, "route_template": recipe.route, "operation_id": recipe.operation_id,
        "request_body_sha256": _sha(recipe.body), "request_body_bytes": len(recipe.body),
        "status_code": response.status_code, "request_id": response.request_id,
        "response_sha256": response.body_sha256, "response_bytes": response.body_bytes,
        "etag": response.etag, "provenance": dict(response.provenance),
        "scope": "Offline integrity and local protocol receipt only; excludes credentials, raw data and user query values.",
    }


def _validate_local_client(client) -> None:
    try:
        admit_local_client(client)
    except LocalTransportError:
        raise ClientContractError("execution requires default credential-free local TestClient") from None


def _send_local(client, method: str, target: str, body: bytes, headers: dict) -> tuple[int, bytes, dict]:
    try:
        return send_local(client, method, target, body, headers)
    except LocalTransportError:
        raise ClientContractError("exact local transport verification failed") from None


def _execute_local_response(client, recipe: RequestRecipe) -> tuple[VerifiedResponse, bytes, dict]:
    """Explicit local ASGI TestClient witness; never creates a network client."""
    _assert_recipe(recipe)
    status, body, headers = _send_local(client, recipe.method, recipe.target, recipe.body, recipe.headers)
    return validate_response(recipe, status=status, headers=headers, body=body), body, headers


def execute_local(client, recipe: RequestRecipe) -> tuple[VerifiedResponse, bytes]:
    verified, body, _ = _execute_local_response(client, recipe)
    return verified, body
