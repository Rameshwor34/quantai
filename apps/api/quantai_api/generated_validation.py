"""Factory-only generated validation ASGI contract, never mounted to public API.

Request bodies contain only fixed synthetic fixture identities and declarations,
not source payloads or paths. Exact reviewed fixture pins are mandatory.
"""
from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from quantai import local_validation_sdk as sdk
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.validation_change_control import bounded_json, digest, require
from quantai_api.resilience import InvalidJSON, _strict_json, _validate_header_fields

REQUEST_SCHEMA = "quantai-generated-validation-request-v1"
RESPONSE_SCHEMA = "quantai-generated-validation-response-v1"
ROUTE = "/generated-validation/v1/run"
OPENAPI = "/openapi.json"
VERSION = "generated-validation-v1"
MAX_BODY = 4096
MAX_OUTPUT = 32768
MAX_ENCODED = 24576
PIN = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$", min_length=64, max_length=64)]
Family = Literal["strategy", "forecast", "portfolio", "fill"]
Status = Literal["descriptive_support_present", "support_withheld", "declared_snapshot_complete",
                 "declared_snapshots_match", "reconciliation_blocked"]
UNITS = {
    "strategy": "daily_simple_fraction",
    "forecast": "binary_event_probability",
    "portfolio": "declared_base_minor_exact_rationals",
    "fill": "declared_account_currency_exact_rationals",
}
# Names are fixed reviewed generated fixtures. The caller cannot supply a source
# path, external URL, payload or a different digest over HTTP.
FIXTURES = {
    "strategy": ("import_preflight_strategy_synthetic.txt",
                 "320c006e742f342f555e2dcc6b74a80376d6eb29e0cd226a6b156a3d8e0f26fe",
                 "9bd04d831e786fd4f8aed127f97bbb0992ba2a2efb44452b71b45128e7a67a15"),
    "forecast": ("external_forecasts_synthetic.txt",
                 "2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4",
                 "a49554feacfbfbe1f9323211d8720b245a19a1802014733eca6b100ffd41d1f0"),
    "portfolio": ("private_portfolio_table_native_synthetic.json",
                  "44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342",
                  "487adf270c2dda0be3ccc0e89968072e578e8476beccf5e537936ed8d7bc4633"),
    "fill": ("executed_fill_ledger_synthetic.json",
             "7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e",
             "21a969de74cca1634c8c3f245b6a78b2f93b1af74e17905bb6d081a22f32a177"),
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class BaseRequest(StrictModel):
    schema_version: Literal["quantai-generated-validation-request-v1"]
    source_sha256: PIN
    metadata_sha256: PIN


class StrategyGeneratedRequest(BaseRequest):
    family: Literal["strategy"]
    fixture_id: Literal["strategy-synthetic-v1"]
    units: Literal["daily_simple_fraction"]
    basis: Literal["gross", "net"]
    clock: Literal["business_daily", "calendar_daily"]


class ForecastGeneratedRequest(BaseRequest):
    family: Literal["forecast"]
    fixture_id: Literal["forecast-synthetic-v1"]
    units: Literal["binary_event_probability"]
    horizon_minutes: StrictInt = Field(ge=1, le=10080)
    as_of_utc: Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                                  max_length=20)]
    block_length_issue_clusters: StrictInt = Field(ge=1, le=32)


class PortfolioGeneratedRequest(BaseRequest):
    family: Literal["portfolio"]
    fixture_id: Literal["portfolio-synthetic-v1"]
    units: Literal["declared_base_minor_exact_rationals"]
    mode: Literal["offline-valuation"]
    holding_basis: Literal["fixed_long_only_no_liabilities"]


class FillGeneratedRequest(BaseRequest):
    family: Literal["fill"]
    fixture_id: Literal["fill-synthetic-v1"]
    units: Literal["declared_account_currency_exact_rationals"]
    execution_scope: Literal["actual_reported_executions_not_orders"]
    cash_flow_scope: Literal["fills_and_fees_only_no_other_movements"]


GeneratedRequest = Annotated[
    StrategyGeneratedRequest | ForecastGeneratedRequest | PortfolioGeneratedRequest | FillGeneratedRequest,
    Field(discriminator="family"),
]
REQUESTS = {
    "strategy": StrategyGeneratedRequest, "forecast": ForecastGeneratedRequest,
    "portfolio": PortfolioGeneratedRequest, "fill": FillGeneratedRequest,
}


class GeneratedResponse(StrictModel):
    schema_version: Literal["quantai-generated-validation-response-v1"]
    scope: Literal["fixed_synthetic_fixture_in_process_only"]
    family: Family
    fixture_id: str = Field(max_length=40)
    units: Literal["daily_simple_fraction", "binary_event_probability", "declared_base_minor_exact_rationals",
                   "declared_account_currency_exact_rationals"]
    source_sha256: PIN
    metadata_sha256: PIN
    native_status: Status
    preflight_status: Literal["preflight_ready_for_designated_native_validation"]
    native_receipt_sha256: PIN
    native_receipt_base64: str = Field(max_length=MAX_ENCODED)
    preflight_sha256: PIN
    preflight_base64: str = Field(max_length=MAX_ENCODED)
    redacted_summary_sha256: PIN
    redacted_summary_base64: str = Field(max_length=MAX_ENCODED)
    independent_validation_established: Literal[False]
    actual_customer_data_used: Literal[False]
    public_deployment_authorized: Literal[False]
    trade_authorized: Literal[False]


class GeneratedError(StrictModel):
    detail: str = Field(max_length=80)


@dataclass(frozen=True, slots=True)
class Fixture:
    family: str
    source: sdk.PinnedBytes = field(repr=False)
    metadata: sdk.PinnedBytes = field(repr=False)


def load_fixture(folder: Path, family: str) -> Fixture:
    require(type(family) is str and family in FIXTURES, "unsupported generated fixture")
    name, source_pin, metadata_pin = FIXTURES[family]
    source_path = _checked_local_path(folder/name, exists=True)
    metadata_path = _checked_local_path(folder/f"import_preflight_{family}_metadata_synthetic.json", exists=True)
    source = sdk.PinnedBytes.read(source_path, source_pin, limit=preflight.FAMILIES[family][1])
    metadata = sdk.PinnedBytes.read(metadata_path, metadata_pin, limit=preflight.MAX_METADATA)
    return Fixture(family, source, metadata)


def request_for(fixture: Fixture):
    family = fixture.family
    values = bounded_json(fixture.metadata.data)
    require(values["family"] == family and values["source_authorization"] == "user_owned_or_authorized",
            "generated metadata contract mismatch")
    payload = {
        "schema_version": REQUEST_SCHEMA, "family": family, "fixture_id": family+"-synthetic-v1",
        "units": UNITS[family], "source_sha256": fixture.source.expected_sha256,
        "metadata_sha256": fixture.metadata.expected_sha256, **values["declarations"],
    }
    return REQUESTS[family].model_validate(payload)


def generated_sdk_result(fixture: Fixture):
    request = request_for(fixture)
    # This helper runs only the exact whitelisted fixture pins; not callable with
    # arbitrary customer data even if a caller constructs the Fixture manually.
    require((fixture.source.expected_sha256, fixture.metadata.expected_sha256) == FIXTURES[fixture.family][1:],
            "generated fixture pins mismatch")
    diagnostic = sdk.run_preflight(sdk.PreflightRequest(fixture.family, fixture.source, fixture.metadata))
    require(diagnostic.status == "preflight_ready_for_designated_native_validation", "generated preflight blocked")
    if isinstance(request, StrategyGeneratedRequest):
        result = sdk.run_strategy(sdk.StrategyRequest(fixture.source, request.basis, request.clock))
    elif isinstance(request, ForecastGeneratedRequest):
        result = sdk.run_forecast(sdk.ForecastRequest(fixture.source, request.horizon_minutes,
                                                    request.as_of_utc, request.block_length_issue_clusters))
    elif isinstance(request, PortfolioGeneratedRequest):
        result = sdk.run_portfolio(sdk.PortfolioRequest(fixture.source))
    else:
        result = sdk.run_fill(sdk.FillRequest(fixture.source))
    return diagnostic, result


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def expected_response(fixture: Fixture) -> GeneratedResponse:
    diagnostic, result = generated_sdk_result(fixture)
    summary = result.redacted_summary()
    family = fixture.family
    return GeneratedResponse(
        schema_version=RESPONSE_SCHEMA, scope="fixed_synthetic_fixture_in_process_only",
        family=family, fixture_id=family+"-synthetic-v1", units=UNITS[family],
        source_sha256=fixture.source.expected_sha256, metadata_sha256=fixture.metadata.expected_sha256,
        native_status=result.status, preflight_status=diagnostic.status,
        native_receipt_sha256=result.receipt_sha256, native_receipt_base64=_b64(result.receipt),
        preflight_sha256=diagnostic.receipt_sha256, preflight_base64=_b64(diagnostic.receipt),
        redacted_summary_sha256=digest(summary), redacted_summary_base64=_b64(summary),
        independent_validation_established=False, actual_customer_data_used=False,
        public_deployment_authorized=False, trade_authorized=False,
    )


class GeneratedGuard:
    """Small in-process boundary; reuse existing bounded strict JSON/header checks."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_guard(event):
            if event["type"] == "http.response.start":
                h = [(k, v) for k, v in event.get("headers", []) if k.lower() not in {
                    b"cache-control", b"x-content-type-options", b"x-quantai-generated-contract",
                }]
                h.extend([(b"cache-control", b"private, no-store"), (b"x-content-type-options", b"nosniff"),
                          (b"x-quantai-generated-contract", VERSION.encode("ascii"))])
                event = {**event, "headers": h}
            await send(event)

        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send_guard)

        if (not scope.get("client") or scope["client"][0] != "testclient"
                or not scope.get("server") or scope["server"][0] != "testserver"):
            await reject(403, "in_process_testclient_only")
            return
        path, method = scope.get("path"), scope.get("method")
        if path not in (ROUTE, OPENAPI):
            await reject(404, "unsupported_generated_route")
            return
        if (path == ROUTE and method != "POST") or (path == OPENAPI and method != "GET"):
            await reject(405, "unsupported_generated_method")
            return
        if scope.get("raw_path") != path.encode("ascii"):
            await reject(400, "noncanonical_generated_path")
            return
        if scope.get("query_string"):
            await reject(400, "unexpected_generated_query")
            return
        headers = scope.get("headers", [])
        try:
            _validate_header_fields(headers)
        except ValueError:
            await reject(400, "invalid_generated_headers")
            return
        if any(k.lower() in {b"authorization", b"proxy-authorization", b"cookie"} for k, _ in headers):
            await reject(400, "credential_fields_not_admitted")
            return
        if method == "GET":
            if any(k.lower() == b"content-length" and v != b"0" for k, v in headers):
                await reject(400, "unexpected_generated_body")
                return
            await self.app(scope, receive, send_guard)
            return
        lengths = [v for k, v in headers if k.lower() == b"content-length"]
        types = [v for k, v in headers if k.lower() == b"content-type"]
        encodings = [v.lower() for k, v in headers if k.lower() == b"content-encoding"]
        if (len(lengths) != 1 or len(lengths[0]) > 10 or not lengths[0].isdigit()
                or any(k.lower() == b"transfer-encoding" for k, _ in headers)):
            await reject(400, "invalid_generated_framing")
            return
        if types != [b"application/json"] or (encodings and encodings != [b"identity"]):
            await reject(415, "unsupported_generated_content_type")
            return
        if int(lengths[0]) > MAX_BODY:
            await reject(413, "generated_body_too_large")
            return
        body = bytearray()
        frames = 0
        deadline = asyncio.get_running_loop().time()+5
        try:
            while True:
                left = deadline-asyncio.get_running_loop().time()
                if left <= 0:
                    raise TimeoutError
                event = await asyncio.wait_for(receive(), timeout=left)
                if event.get("type") != "http.request":
                    await reject(400, "invalid_generated_framing")
                    return
                chunk, more = event.get("body", b""), event.get("more_body", False)
                frames += 1
                if type(chunk) is not bytes or type(more) is not bool or frames > 32:
                    await reject(400, "invalid_generated_framing")
                    return
                if len(chunk) > MAX_BODY-len(body):
                    await reject(413, "generated_body_too_large")
                    return
                body.extend(chunk)
                if not more:
                    break
        except TimeoutError:
            await reject(400, "generated_body_deadline")
            return
        if len(body) != int(lengths[0]):
            await reject(400, "generated_length_mismatch")
            return
        try:
            _strict_json(bytes(body))
        except InvalidJSON:
            await reject(422, "invalid_generated_json")
            return
        delivered = False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return {"type": "http.disconnect"}
        await self.app(scope, replay, send_guard)


def create_generated_validation_app(fixtures: Path) -> FastAPI:
    """Only a factory: no module app object, server launch, or public router."""
    loaded = {family: load_fixture(fixtures, family) for family in FIXTURES}
    app = FastAPI(title="QuantAI generated fixture validation", version=VERSION,
                  docs_url=None, redoc_url=None, openapi_url=OPENAPI)
    app.add_middleware(GeneratedGuard)

    @app.exception_handler(RequestValidationError)
    async def malformed(_request, _exc):
        return JSONResponse({"detail": "invalid_generated_validation_request"}, status_code=422)

    @app.post(ROUTE, response_model=GeneratedResponse, operation_id="generated_fixture_validation_v1",
              responses={code: {"model": GeneratedError} for code in (400, 403, 409, 413, 415, 422, 503)})
    def run(request: GeneratedRequest):
        fixture = loaded[request.family]
        if canonical(request.model_dump(mode="json")) != canonical(request_for(fixture).model_dump(mode="json")):
            return JSONResponse({"detail": "generated_fixture_declaration_or_pin_mismatch"}, status_code=409)
        try:
            return expected_response(fixture)
        except (ValueError, TypeError, KeyError, ArithmeticError):
            return JSONResponse({"detail": "generated_native_result_unavailable"}, status_code=503)

    return app
