"""Stable response shapes and HTTP metadata; validate without transforming bytes."""
from __future__ import annotations

import hashlib
from typing import Annotated, Any, Literal

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from quantai_api import schemas
from quantai_api.contract import CONTRACT_VERSION, canonical_json
from quantai_api.store import RUN_ID_RE

Count = Annotated[int, Field(ge=0)]
Number = Annotated[float, Field(allow_inf_nan=False)]
SHA256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
RunId = Annotated[str, Field(pattern="^" + RUN_ID_RE.pattern + "$")]


class Payload(BaseModel):
    """Required known fields are checked; extra original response fields remain intact."""
    model_config = ConfigDict(strict=True, extra="allow", allow_inf_nan=False)


class DependencyPayload(Payload):
    status: Literal["ok", "degraded"]
    api_version: str
    checks: dict[str, bool]
    approved_synthetic_panels: dict[str, bool]
    scope: str


class LivePayload(Payload):
    status: Literal["alive"]
    api_version: str
    scope: str


class MetricsCounterPayload(Payload):
    completed: Count
    incomplete: Count
    get: Count
    post: Count
    other: Count
    status_2xx: Count = Field(alias="2xx")
    status_3xx: Count = Field(alias="3xx")
    status_4xx: Count = Field(alias="4xx")
    status_5xx: Count = Field(alias="5xx")
    other_status: Count
    admission_busy: Count
    response_bytes: Count
    request_bytes: Count
    duration_ms: Count


class HistogramPayload(Payload):
    upper_bounds_inclusive: list[Count]
    counts: list[Count]
    overflow_bucket: Literal[True]
    cumulative: Literal[False]


class MetricsPayload(Payload):
    version: Literal["process-metrics-v1"]
    inflight: Count
    counters: MetricsCounterPayload
    latency_histogram_ms: HistogramPayload
    scope: str


class OperationPayload(Payload):
    method: str
    path: str
    alias: str
    operation_id: str
    alias_operation_id: str
    request_schema_declared: bool
    operation_sha256: SHA256


class ContractPayload(Payload):
    contract_version: Literal[CONTRACT_VERSION]
    api_version: str
    openapi_version: str
    canonical_schema_sha256: SHA256
    operation_count: Count
    canonical_operation_count: Count
    operations: list[OperationPayload]
    schema_endpoint: str
    scope: str


class LimitsPayload(Payload):
    request_bytes: Count
    catalogue_page_size: Count


class ResiliencePayload(Payload):
    contract: str
    query_bytes: Count
    json_depth: Count
    json_nodes: Count
    json_string: Count
    response_bytes: Count
    process_concurrent_posts: Count
    request_encoding: str
    cache_policy: str
    scope: str


class CapabilitiesPayload(Payload):
    api_version: str
    features: dict[str, str]
    limits: LimitsPayload
    resilience: ResiliencePayload
    training: Literal[False]
    live_trading: Literal[False]
    live_market_data: Literal[False]
    disclaimer: str


class RunConfigPayload(Payload):
    universe: schemas.Universe
    model: schemas.ModelName
    splitter: Literal["pwf", "kfold"]
    cost_bps: Literal[0, 5, 10, 20]
    seed: Literal[42, 43, 44]


class RunIdentityPayload(Payload):
    run_id: RunId
    config: RunConfigPayload


class RunSummaryPayload(RunIdentityPayload):
    summary: dict[str, Number | bool | None]


class CataloguePayload(Payload):
    items: list[RunSummaryPayload]
    total: Count
    offset: Count
    limit: Count
    next_offset: Count | None
    sort: str
    scope: str


class CompareBasisPayload(Payload):
    data: str
    eval_start: str
    eval_end: str
    n_days: Count
    periods_per_year: Number
    git_commit: str
    universe: schemas.Universe
    published_dates: list[str]
    published_date_count: Count
    date_scope: str


class MetricDeltaPayload(Payload):
    left: Number | None
    right: Number | None
    right_minus_left: Number | None


class ComparePayload(Payload):
    left: RunIdentityPayload
    right: RunIdentityPayload
    basis: CompareBasisPayload
    metrics: dict[str, MetricDeltaPayload]
    configuration_differences: list[str]
    interpretation: str


class ReturnsInfoPayload(Payload):
    id: str
    assets: list[str]
    n_assets: Count
    n_obs: Count
    start: str
    end: str
    periods_per_year: Number
    note: str


class ReturnsCataloguePayload(Payload):
    items: list[ReturnsInfoPayload]
    total: Count


class ProvenancePayload(Payload):
    catalogue_generated_at: str | None
    catalogue_git_commit: str | None
    data_note: str | None
    evidence_status: Any
    manifest_generated_at: str | None
    manifest_available: bool
    manifest_note: str | None
    datasets: list[dict[str, Any]]
    real_data_attribution: str | None
    assurance: str


class PanelBasisPayload(Payload):
    returns_set: schemas.ReturnsSet
    synthetic: Literal[True]
    canonical_json_sha256: SHA256
    n_assets: Count
    n_obs: Count
    start: str
    end: str
    portfolio: str
    units: str
    scope: str


class ForecastBasisPayload(PanelBasisPayload):
    window: Count
    alpha: Number
    horizon_observations: Literal[1]
    evaluation_start: str
    evaluation_end: str
    method: str


class TransitionPayload(Payload):
    n00: Count
    n01: Count
    n10: Count
    n11: Count


class CoveragePayload(Payload):
    n: Count
    nominal_rate: Number
    strict_hits: Count
    ties: Count
    strict_rate: Number
    weak_rate: Number
    transitions: TransitionPayload
    rate_after_no_hit: Number | None
    rate_after_hit: Number | None
    expected_iid_hits: Number


class ScorePayload(Payload):
    n: Count
    mean_pinball: Number
    mean_es_residual: Number
    mean_upper_excess: Number


class ForecastPayload(Payload):
    basis: ForecastBasisPayload
    coverage: CoveragePayload
    scores: ScorePayload
    note: str


Interval = Annotated[list[Number], Field(min_length=2, max_length=2)]


class BootstrapIntervalsPayload(Payload):
    strict_rate: Interval
    mean_pinball: Interval
    mean_es_residual: Interval


class BootstrapDetailsPayload(Payload):
    n: Count
    block_len: Count
    n_boot: Count
    level: Number
    intervals: BootstrapIntervalsPayload
    conditional_on_forecasts: Literal[True]


class BootstrapPayload(Payload):
    basis: ForecastBasisPayload
    seed: Count
    bootstrap: BootstrapDetailsPayload
    note: str


class DrawdownEpisodePayload(Payload):
    peak: str | None
    start: str
    trough: str
    recovery: str | None
    depth: Number
    duration_observations: Count
    recovered: bool


class DrawdownsPayload(Payload):
    basis: PanelBasisPayload
    episode_count: Count
    recovered_count: Count
    episodes: list[DrawdownEpisodePayload]
    note: str


class MineOperatingAssumptions(Payload):
    price: Number
    difficulty: Number
    tariff: Number
    rig: schemas.RigName
    subsidy: Number
    uptime: Number
    auxiliary_power_fraction: Number
    fixed_cost_usd_day: Number
    fee_share: Number
    pool_fee: Number


class OperatingPayload(Payload):
    version: Literal["operating-cost-v1"]
    revenue_usd_day: Number
    kwh_day: Number
    power_cost_usd_day: Number
    fixed_cost_usd_day: Number
    margin_usd_day: Number
    breakeven_tariff_usd_kwh: Number | None
    uptime: Number
    auxiliary_power_fraction: Number
    note: str
    assumptions: MineOperatingAssumptions
    limitations: str


class ExecutionScenarioPayload(Payload):
    participation_limit: Number
    terminal_nav: Number
    cost: Number
    impact: Number
    filled_notional: Number
    unfilled_notional: Number
    reconciles: bool


class ExecutionCapacityPayload(Payload):
    version: Literal["execution-capacity-v1"]
    synthetic: Literal[True]
    canonical_json_sha256: SHA256
    start: str
    end: str
    n_assets: Count
    assumptions: dict[str, Any]
    scenarios: list[ExecutionScenarioPayload]
    note: str


class WitnessBasisPayload(Payload):
    generator: str
    assumptions: dict[str, Any]
    reward_matrix_sha256_f64le_c_order: SHA256
    synthetic: Literal[True]
    note: str


class PairBasisPayload(WitnessBasisPayload):
    configuration_sha256: SHA256


class DistributionPayload(Payload):
    mean: Number
    mc_standard_error: Number | None
    p10: Number
    p50: Number
    p90: Number


class PaybackPayload(Payload):
    defined: bool
    recovered_count: Count | None
    right_censored_count: Count | None
    recovered_fraction: Number | None


class EconomicSummaryPayload(Payload):
    n_paths: Count
    days: Count
    npv_usd: DistributionPayload
    net_operating_cash_usd: DistributionPayload
    liquidity_shortfall: DistributionPayload
    payback: PaybackPayload
    assumptions: dict[str, Any]
    note: str


class EconomicPayload(Payload):
    version: Literal["daily-economic-v1"]
    basis: WitnessBasisPayload
    scenario: dict[str, Any]
    summary: EconomicSummaryPayload
    energy_kwh_total: Number
    electricity_cost_usd_total: Number
    operating_cost_usd_total: Number


class EconomicPairPayload(Payload):
    version: Literal["paired-daily-economic-v1"]
    basis: PairBasisPayload
    baseline_assumptions: dict[str, Any]
    variant_assumptions: dict[str, Any]
    baseline: EconomicSummaryPayload
    variant: EconomicSummaryPayload
    paired_npv_delta_usd: DistributionPayload
    paired_liquidity_shortfall_delta: DistributionPayload
    scope: str


class ValidationIssue(Payload):
    loc: list[str | int]
    type: str
    msg: str


class ErrorPayload(Payload):
    detail: str | list[ValidationIssue]


class ResponseShapeError(RuntimeError):
    """Known response shape violated; never include payload or validator details."""


def validate_payload(model: type[BaseModel], payload: dict) -> None:
    try:
        model.model_validate(payload, strict=True)
    except ValidationError:
        raise ResponseShapeError("response contract validation failed") from None


def typed_json(model: type[BaseModel], payload: dict, *, status_code: int = 200) -> JSONResponse:
    validate_payload(model, payload)
    # Important: do not model_dump the validation result; preserve the original bytes,
    # key order, nulls, and extra fields.
    return JSONResponse(payload, status_code=status_code)


BASE_HEADERS = {
    "X-Request-ID": {"required": True, "description": "Generated server correlation identifier.",
                     "schema": {"type": "string", "pattern": "^[0-9a-f]{32}$"}},
    "X-QuantAI-API-Version": {"required": True, "schema": {"type": "string"}},
    "X-QuantAI-Contract-Version": {"required": True, "schema": {"type": "string", "const": CONTRACT_VERSION}},
    "X-Content-Type-Options": {"required": True, "schema": {"type": "string", "const": "nosniff"}},
    "Cache-Control": {"required": True, "schema": {"type": "string", "const": "private, no-store"}},
}
SNAPSHOT_HEADERS = BASE_HEADERS | {
    "Cache-Control": {"required": True, "schema": {"type": "string", "const": "public, no-cache"}},
    "ETag": {"required": True, "description": "Strong validator of exact snapshot representation.",
             "schema": {"type": "string", "pattern": '^"[0-9a-f]{64}"$'}},
    "X-QuantAI-Representation-SHA256": {
        "required": True, "description": "Digest of the representation (prior representation on 304).",
        "schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    },
}
ERROR_HEADERS = BASE_HEADERS | {
    "X-QuantAI-Error-Code": {"required": True, "schema": {"type": "string"}},
}


HEADER_COMPONENTS = {
    "RequestId": BASE_HEADERS["X-Request-ID"],
    "ApiVersion": BASE_HEADERS["X-QuantAI-API-Version"],
    "ContractVersion": BASE_HEADERS["X-QuantAI-Contract-Version"],
    "ContentTypeOptions": BASE_HEADERS["X-Content-Type-Options"],
    "PrivateCache": BASE_HEADERS["Cache-Control"],
    "PublicCache": SNAPSHOT_HEADERS["Cache-Control"],
    "SnapshotETag": SNAPSHOT_HEADERS["ETag"],
    "RepresentationSHA256": SNAPSHOT_HEADERS["X-QuantAI-Representation-SHA256"],
    "ErrorCode": ERROR_HEADERS["X-QuantAI-Error-Code"],
    "RetryAfter": {"required": True, "schema": {"type": "string"}},
    "Attachment": {"required": True, "schema": {"type": "string"}},
}


def install_header_components(schema: dict) -> dict:
    """Attach reusable definitions to keep the canonical schema bounded."""
    components = schema.setdefault("components", {})
    components.setdefault("headers", {}).update(HEADER_COMPONENTS)
    # FastAPI emits repeated error/304 response objects for every alias.
    # Share them at the response-object level too, retaining their schema refs.
    shared = components.setdefault("responses", {})
    for methods in schema.get("paths", {}).values():
        for operation in methods.values():
            if not isinstance(operation, dict):
                continue
            for code, response in list(operation.get("responses", {}).items()):
                if code == "200" or "$ref" in response:
                    continue
                digest = hashlib.sha256(canonical_json(response)).hexdigest()
                name = "QuantAIResponse_" + code + "_" + digest
                shared[name] = response
                operation["responses"][code] = {"$ref": "#/components/responses/" + name}
    return schema


def _header_refs(*, snapshot: bool = False, error: bool = False, retry: bool = False,
                 attachment: bool = False) -> dict:
    mapping = {
        "X-Request-ID": "RequestId", "X-QuantAI-API-Version": "ApiVersion",
        "X-QuantAI-Contract-Version": "ContractVersion", "X-Content-Type-Options": "ContentTypeOptions",
        "Cache-Control": "PublicCache" if snapshot else "PrivateCache",
    }
    if snapshot:
        mapping.update({"ETag": "SnapshotETag", "X-QuantAI-Representation-SHA256": "RepresentationSHA256"})
    if error:
        mapping["X-QuantAI-Error-Code"] = "ErrorCode"
    if retry:
        mapping["Retry-After"] = "RetryAfter"
    if attachment:
        mapping["Content-Disposition"] = "Attachment"
    return {name: {"$ref": "#/components/headers/" + component} for name, component in mapping.items()}


def response_docs(*, snapshot=False, post=False, csv=False, degraded_model=None, not_found=False, conflict=False) -> dict:
    """Document middleware/route statuses and metadata without changing response serialization."""
    docs = {200: {"headers": _header_refs(snapshot=snapshot)}}
    for status in (400, 414, 422, 500, 503):
        docs[status] = {"model": ErrorPayload, "headers": _header_refs(error=True)}
    if degraded_model:
        # Explicit named refs avoid FastAPI's route-dependent title for a
        # generated union, preserving exact root/alias schema parity.
        docs[503] = {"headers": _header_refs(error=True), "content": {"application/json": {"schema": {
            "anyOf": [{"$ref": "#/components/schemas/" + degraded_model.__name__},
                      {"$ref": "#/components/schemas/ErrorPayload"}],
        }}}}
    if snapshot:
        docs[304] = {"description": "Unchanged representation; no response body.", "headers": _header_refs(snapshot=True)}
    if post:
        for status in (413, 415, 429):
            docs[status] = {"model": ErrorPayload, "headers": _header_refs(error=True, retry=status == 429)}
    if not_found:
        docs[404] = {"model": ErrorPayload, "headers": _header_refs(error=True)}
    if conflict:
        docs[409] = {"model": ErrorPayload, "headers": _header_refs(error=True)}
    if csv:
        docs[200] = {
            "headers": _header_refs(attachment=True),
            "content": {"text/csv": {"schema": {"type": "string"}, "description": "Aggregate CSV; no raw input rows."}},
        }
    return docs


def response_coverage(schema: dict) -> dict:
    """Count documented canonical success response shapes, distinguishing generic JSON schemas."""
    rows = []
    for path, methods in sorted(schema["paths"].items()):
        if path.startswith("/api/"):
            continue
        for method, operation in sorted(methods.items()):
            success = operation.get("responses", {}).get("200", {})
            content = success.get("content", {})
            json_shape = content.get("application/json", {}).get("schema", {})
            csv_shape = content.get("text/csv", {}).get("schema", {})
            kind = "typed_json" if "$ref" in json_shape else "typed_csv" if csv_shape.get("type") == "string" else "dynamic_or_untyped"
            rows.append({"path": path, "method": method.upper(), "shape": kind,
                         "declared_success_headers": len(success.get("headers", {}))})
    counts = {kind: sum(row["shape"] == kind for row in rows)
              for kind in ("typed_json", "typed_csv", "dynamic_or_untyped")}
    return {"canonical_operations": len(rows), "counts": counts, "operations": rows,
            "scope": "Declared 200 shapes only; typed models require known fields and may retain dynamic extensions. "
                     "Dynamic results remain explicitly untyped; static docs alone do not verify runtime response semantics."}
