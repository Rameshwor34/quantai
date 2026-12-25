"""FastAPI application for QuantAI.

Routes (also mounted under /api for CloudFront):
  GET  /health
  GET  /capabilities          API features and request limits
  GET  /runs                  Filtered, paginated demo catalogue
  GET  /runs/compare          Descriptive historical snapshot comparison
  GET  /evidence/provenance   Published data attribution and evidence vintage
  GET  /portfolio/returns-sets Available demo return panels
  POST /runs                  {universe, model, splitter, cost_bps, seed} -> {run_id}
  GET  /runs/{run_id}         metrics, intervals, equity series, data hashes, git commit
  POST /portfolio/optimise    {returns_set, method, alpha, bounds} -> {weights, VaR, CVaR, ...}
  POST /mine/simulate         {price, difficulty, tariff, rig, ...} -> {margin, breakeven, loss_probability, ...}
  GET  /btcx/metrics          BTC-X leaderboard, per-step curve, H3 test
  GET  /hypotheses            H1-H4 verdicts
  GET  /readings              MineAI readings A-D

The public demo serves precomputed runs only; it never trains a model in the request path.
Research and education only. Not financial advice. No live trading or mining.
"""

from __future__ import annotations

import hashlib
import os
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum

from quantai_api import __version__
from quantai_api.advanced_research import (
    coverage_stress,
    economic,
    economic_pair,
    economic_pair_csv,
    execution_capacity,
    tail_compare,
)
from quantai_api.contract import canonical_json, contract_inventory, stable_operation_id
from quantai_api.discovery import (
    MAX_PAGE_SIZE,
    IncomparableRuns,
    catalogue,
    compare,
    provenance,
    returns_catalogue,
)
from quantai_api.metrics import METRICS
from quantai_api.research import (
    forecast_bootstrap,
    forecast_csv,
    forecast_summary,
    operating,
    portfolio_drawdowns,
    sensitivity,
)
from quantai_api.resilience import (
    MAX_CONCURRENT_POSTS,
    MAX_JSON_DEPTH,
    MAX_JSON_NODES,
    MAX_JSON_STRING,
    MAX_QUERY_BYTES,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    ResilienceMiddleware,
    conditional_tags,
    safe_location,
)
from quantai_api.response_contracts import (
    BootstrapPayload,
    CapabilitiesPayload,
    CataloguePayload,
    ComparePayload,
    ContractPayload,
    DependencyPayload,
    DrawdownsPayload,
    EconomicPairPayload,
    EconomicPayload,
    ExecutionCapacityPayload,
    ForecastPayload,
    LivePayload,
    MetricsPayload,
    OperatingPayload,
    ProvenancePayload,
    ReturnsCataloguePayload,
    install_header_components,
    response_docs,
    typed_json,
    validate_payload,
)
from quantai_api.schemas import (
    CoverageStressRequest,
    DrawdownRequest,
    ExecutionCapacityRequest,
    ForecastBootstrapRequest,
    ForecastRequest,
    HealthResponse,
    MineEconomicRequest,
    MineOperatingRequest,
    MinePairedEconomicRequest,
    MineRequest,
    MineSensitivityRequest,
    ModelName,
    PortfolioRequest,
    RunRequest,
    RunResponse,
    SplitterName,
    TailComparisonRequest,
    Universe,
)
from quantai_api.service import (
    ReturnsSetNotFound,
    RunNotFound,
    lookup_run,
    optimise_portfolio,
    simulate_mine,
)
from quantai_api.store import StoreDataError, WebStore, default_store
from quantai_api.workload import WorkloadBusy, admitted

DISCLAIMER = "Research and education only. Not financial advice. No live trading or mining."

app = FastAPI(
    title="QuantAI API",
    version=__version__,
    description="Evidence-first quant research platform (roadmap F7). " + DISCLAIMER,
    generate_unique_id_function=stable_operation_id,
)
app.add_middleware(ResilienceMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["ETag", "X-Request-ID", "X-QuantAI-API-Version", "X-QuantAI-Contract-Version",
                    "X-QuantAI-Error-Code", "X-QuantAI-Representation-SHA256"],
)

router = APIRouter()


def _store(request: Request | None = None) -> WebStore:
    if request is not None:
        store = getattr(request.app.state, "store", None)
        if store is not None:
            return store
    env_dir = os.environ.get("QUANTAI_WEB_DATA_DIR", "").strip()
    if env_dir:
        return WebStore(env_dir)
    return default_store()


@app.exception_handler(StoreDataError)
async def invalid_store(request: Request, exc: StoreDataError) -> JSONResponse:
    # Internal paths, parser messages and artifact content never enter a public error.
    return JSONResponse({"detail": "public demo data is unavailable or invalid"}, status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Validation errors can contain user-supplied NaN/Infinity, which cannot
    # be emitted as strict JSON. Return stable error locations/types/messages.
    detail = [{"loc": safe_location(err.get("loc", ()), extra=err.get("type") == "extra_forbidden"), "type": err.get("type", "invalid_request"),
               "msg": ("invalid request" if err.get("type") in {"value_error", "assertion_error"}
                       else err.get("msg", "invalid request"))} for err in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@router.get("/health", response_model=HealthResponse, responses=response_docs(degraded_model=HealthResponse))
def health(request: Request) -> JSONResponse:
    """Checks that the public catalogue is available and structurally valid."""
    try:
        idx = _store(request).index()
    except StoreDataError:
        return typed_json(HealthResponse, {"status": "degraded", "runs": 0, "trials": 0, "data": "unavailable",
                                           "disclaimer": DISCLAIMER}, status_code=503)
    runs = len(idx["runs"])
    trials = idx["protocol"].get("trials_logged", 0)
    if not runs:
        return typed_json(HealthResponse, {"status": "degraded", "runs": 0, "trials": trials, "data": "unavailable",
                                           "disclaimer": DISCLAIMER}, status_code=503)
    return typed_json(HealthResponse, {"status": "ok", "runs": runs, "trials": trials, "data": "synthetic",
                                       "disclaimer": DISCLAIMER})


@router.get("/health/dependencies", response_model=DependencyPayload, responses=response_docs(degraded_model=DependencyPayload))
def dependency_health(request: Request) -> JSONResponse:
    """Small local numerical checks plus admission of all three pinned synthetic panels."""
    from quantai_api.store import SYNTHETIC_PANEL_SHA256

    checks = {}
    try:
        import numpy as np
        import pandas as pd
        from scipy.stats import norm

        checks["numpy"] = bool(np.dot([1., 2.], [3., 4.]) == 11.)
        checks["pandas"] = bool(pd.Series([1., 3.]).mean() == 2.)
        checks["scipy"] = bool(abs(norm.cdf(0.) - .5) < 1e-12)
    except Exception:
        checks["numeric_smoke"] = False
    panels = {}
    for name in sorted(SYNTHETIC_PANEL_SHA256):
        try:
            result = _store(request).synthetic_panel(name)
            panels[name] = result is not None
        except (StoreDataError, ValueError):
            panels[name] = False
    healthy = all(checks.values()) and all(panels.values())
    return typed_json(DependencyPayload, {
        "status": "ok" if healthy else "degraded",
        "api_version": __version__, "checks": checks, "approved_synthetic_panels": panels,
        "scope": "local smoke only; no network, market feeds, deployment or comprehensive dependency assurance",
    }, status_code=200 if healthy else 503)


@router.post("/runs", response_model=RunResponse, responses=response_docs(post=True, not_found=True))
def create_run(req: RunRequest, request: Request) -> RunResponse:
    try:
        run_id = lookup_run(_store(request), req)
    except RunNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RunResponse(run_id=run_id)


def _snapshot_response(request: Request, payload: dict, *, canonical: bool = False, model=None) -> Response:
    if model is not None:
        validate_payload(model, payload)
    # Hash exactly the bytes served, rather than timestamps or metadata that
    # can stay unchanged across a correction. Revalidate on every use.
    response = Response(canonical_json(payload), media_type="application/json") if canonical else JSONResponse(payload)
    digest = hashlib.sha256(response.body).hexdigest()
    etag = '"' + digest + '"'
    headers = {"ETag": etag, "Cache-Control": "public, no-cache", "X-QuantAI-Representation-SHA256": digest}
    candidates = conditional_tags(request.scope.get("headers", []))
    if b"*" in candidates or etag.encode("ascii") in candidates:
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return response


@router.get("/health/live", response_model=LivePayload, responses=response_docs())
def liveness() -> JSONResponse:
    """Process responding; does not inspect data or readiness."""
    return typed_json(LivePayload, {"status": "alive", "api_version": __version__,
                         "scope": "process response only; readiness is separate"})


@router.get("/metrics", response_model=MetricsPayload, responses=response_docs())
def metrics() -> JSONResponse:
    """Aggregate local process metrics; never includes identities or raw data."""
    return typed_json(MetricsPayload, METRICS.snapshot())


@router.get("/contract", response_model=ContractPayload, responses=response_docs(snapshot=True))
def api_contract(request: Request) -> Response:
    """Versioned, canonical OpenAPI digest and validated alias inventory."""
    return _snapshot_response(request, contract_inventory(request.app.openapi()), model=ContractPayload)


@router.get("/contract/schema", responses=response_docs(snapshot=True))
def contract_schema(request: Request) -> Response:
    """Exact canonical JSON bytes matching the advertised schema digest."""
    schema = request.app.openapi()
    contract_inventory(schema)
    return _snapshot_response(request, schema, canonical=True)


@router.get("/capabilities", response_model=CapabilitiesPayload, responses=response_docs(snapshot=True))
def capabilities(request: Request) -> Response:
    return _snapshot_response(request, {
        "api_version": __version__,
        "features": {
            "runs": "precomputed lookup, catalogue and descriptive comparison",
            "portfolio": "on-request risk analysis of committed demo returns",
            "mine": "on-request scenario simulation",
            "evidence": "published snapshot metadata; no fresh validation",
            "research_diagnostics": "approved synthetic panels: historical forecast coverage, bootstrap, drawdowns and CSV summary",
            "mine_sensitivity": "bounded common-seed scenario comparisons and operating-cost scenarios",
            "advanced_research": "synthetic tail-model comparison, coverage/stress, capacity and paired economic diagnostics",
            "contract_inventory": "versioned OpenAPI canonical snapshot and alias validation",
            "observability": "server correlation ID, fixed-cardinality process metrics and separate liveness",
        },
        "limits": {"request_bytes": MAX_REQUEST_BYTES, "catalogue_page_size": MAX_PAGE_SIZE},
        "resilience": {
            "contract": "json-research-v2", "query_bytes": MAX_QUERY_BYTES,
            "json_depth": MAX_JSON_DEPTH, "json_nodes": MAX_JSON_NODES, "json_string": MAX_JSON_STRING,
            "response_bytes": MAX_RESPONSE_BYTES, "process_concurrent_posts": MAX_CONCURRENT_POSTS,
            "request_encoding": "UTF-8 JSON, no compressed bodies",
            "cache_policy": "public snapshots revalidate; research POSTs, health and errors no-store",
            "scope": "local process limits, not distributed rate limiting or authentication",
        },
        "training": False, "live_trading": False, "live_market_data": False,
        "disclaimer": DISCLAIMER,
    }, model=CapabilitiesPayload)


@router.get("/runs", response_model=CataloguePayload, responses=response_docs(snapshot=True))
def list_runs(
    request: Request,
    universe: Universe | None = None,
    model: ModelName | None = None,
    splitter: SplitterName | None = None,
    cost_bps: Literal["0", "5", "10", "20"] | None = None,
    seed: Literal["42", "43", "44"] | None = None,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 50,
) -> Response:
    filters = {
        "universe": universe, "model": model,
        "splitter": {"purged_walk_forward": "pwf", "random_kfold": "kfold"}.get(splitter, splitter),
        "cost_bps": int(cost_bps) if cost_bps is not None else None,
        "seed": int(seed) if seed is not None else None,
    }
    return _snapshot_response(request, catalogue(_store(request), filters, offset, limit), model=CataloguePayload)


@router.get("/runs/compare", response_model=ComparePayload, responses=response_docs(snapshot=True, not_found=True, conflict=True))
def compare_runs(
    request: Request,
    left: Annotated[str, Query(min_length=2, max_length=81)],
    right: Annotated[str, Query(min_length=2, max_length=81)],
) -> Response:
    store = _store(request)
    a, b = store.get_runs(left, right)
    if a is None or b is None:
        raise HTTPException(status_code=404, detail="comparison run not found")
    try:
        payload = compare(a, b)
    except IncomparableRuns as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _snapshot_response(request, payload, model=ComparePayload)


@router.get("/evidence/provenance", response_model=ProvenancePayload, responses=response_docs(snapshot=True))
def evidence_provenance(request: Request) -> Response:
    return _snapshot_response(request, provenance(_store(request)), model=ProvenancePayload)


@router.get("/portfolio/returns-sets", response_model=ReturnsCataloguePayload, responses=response_docs(snapshot=True))
def portfolio_returns_sets(request: Request) -> Response:
    return _snapshot_response(request, returns_catalogue(_store(request)), model=ReturnsCataloguePayload)


@router.get("/runs/{run_id}", responses=response_docs(snapshot=True, not_found=True))
def get_run(run_id: str, request: Request) -> Response:
    payload = _store(request).get_run(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return _snapshot_response(request, payload)


@router.post("/portfolio/optimise", responses=response_docs(post=True, not_found=True))
def portfolio_optimise(req: PortfolioRequest, request: Request) -> JSONResponse:
    try:
        payload = _admitted_call(optimise_portfolio, _store(request), req)
    except ReturnsSetNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="request parameters are incompatible with the research calculation") from exc
    return JSONResponse(payload)


@router.post("/mine/simulate", responses=response_docs(post=True))
def mine_simulate(req: MineRequest) -> JSONResponse:
    try:
        payload = _admitted_call(simulate_mine, req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="request parameters are incompatible with the research calculation") from exc
    return JSONResponse(payload)


def _admitted_call(func, *args):
    try:
        with admitted(args[-1]):
            return func(*args)
    except WorkloadBusy as exc:
        raise HTTPException(status_code=429, detail="research workload capacity busy",
                            headers={"Retry-After": "1"}) from exc


def _diagnostic_call(func, *args):
    try:
        return _admitted_call(func, *args)
    except ReturnsSetNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="request parameters are incompatible with the research calculation") from exc


@router.post("/portfolio/forecast", response_model=ForecastPayload, responses=response_docs(post=True, not_found=True))
def portfolio_forecast(req: ForecastRequest, request: Request) -> JSONResponse:
    """Historical one-observation-ahead coverage and scoring on approved synthetic panels."""
    return typed_json(ForecastPayload, _diagnostic_call(forecast_summary, _store(request), req))


@router.post("/portfolio/forecast/bootstrap", response_model=BootstrapPayload, responses=response_docs(post=True, not_found=True))
def portfolio_forecast_bootstrap(req: ForecastBootstrapRequest, request: Request) -> JSONResponse:
    """Conditional circular moving-block intervals (not a new forecast or retraining)."""
    return typed_json(BootstrapPayload, _diagnostic_call(forecast_bootstrap, _store(request), req))


@router.post("/portfolio/drawdowns", response_model=DrawdownsPayload, responses=response_docs(post=True, not_found=True))
def drawdowns(req: DrawdownRequest, request: Request) -> JSONResponse:
    """Peak-to-recovery episode summaries of fixed equal-weight synthetic returns."""
    return typed_json(DrawdownsPayload, _diagnostic_call(portfolio_drawdowns, _store(request), req))


@router.post("/portfolio/forecast/export", response_class=Response, responses=response_docs(post=True, csv=True, not_found=True))
def forecast_export(req: ForecastRequest, request: Request) -> Response:
    """Download one aggregate calibration summary row as CSV; no raw observations."""
    return Response(
        _diagnostic_call(forecast_csv, _store(request), req),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quantai-forecast-summary.csv"'},
    )


@router.post("/mine/operating-cost", response_model=OperatingPayload, responses=response_docs(post=True))
def mine_operating_cost(req: MineOperatingRequest) -> JSONResponse:
    return typed_json(OperatingPayload, _diagnostic_call(operating, req))


@router.post("/mine/sensitivity", responses=response_docs(post=True))
def mine_sensitivity(req: MineSensitivityRequest) -> JSONResponse:
    return JSONResponse(_diagnostic_call(sensitivity, req))


@router.post("/portfolio/tail-compare", responses=response_docs(post=True, not_found=True))
def portfolio_tail_compare(req: TailComparisonRequest, request: Request) -> JSONResponse:
    return JSONResponse(_diagnostic_call(tail_compare, _store(request), req))


@router.post("/portfolio/coverage-stress", responses=response_docs(post=True, not_found=True))
def portfolio_coverage_stress(req: CoverageStressRequest, request: Request) -> JSONResponse:
    return JSONResponse(_diagnostic_call(coverage_stress, _store(request), req))


@router.post("/execution/capacity", response_model=ExecutionCapacityPayload, responses=response_docs(post=True, not_found=True))
def capacity(req: ExecutionCapacityRequest, request: Request) -> JSONResponse:
    return typed_json(ExecutionCapacityPayload, _diagnostic_call(execution_capacity, _store(request), req))


@router.post("/mine/economics", response_model=EconomicPayload, responses=response_docs(post=True))
def mining_economics(req: MineEconomicRequest) -> JSONResponse:
    return typed_json(EconomicPayload, _diagnostic_call(economic, req))


@router.post("/mine/economics/compare", response_model=EconomicPairPayload, responses=response_docs(post=True))
def mining_economics_compare(req: MinePairedEconomicRequest) -> JSONResponse:
    return typed_json(EconomicPairPayload, _diagnostic_call(economic_pair, req))


@router.post("/mine/economics/export", response_class=Response, responses=response_docs(post=True, csv=True))
def mining_economics_export(req: MinePairedEconomicRequest) -> Response:
    return Response(
        _diagnostic_call(economic_pair_csv, req), media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quantai-economic-comparison.csv"'},
    )


@router.get("/btcx/metrics", responses=response_docs(snapshot=True, not_found=True))
def btcx_metrics(request: Request) -> Response:
    payload = _store(request).btcx_metrics()
    if payload is None:
        raise HTTPException(status_code=404, detail="BTC-X metrics not built yet")
    return _snapshot_response(request, payload)


@router.get("/hypotheses", responses=response_docs(snapshot=True, not_found=True))
def hypotheses(request: Request) -> Response:
    payload = _store(request).hypotheses()
    if payload is None:
        raise HTTPException(status_code=404, detail="hypotheses not built yet")
    return _snapshot_response(request, payload)


@router.get("/readings", responses=response_docs(snapshot=True, not_found=True))
def readings(request: Request) -> Response:
    payload = _store(request).readings()
    if payload is None:
        raise HTTPException(status_code=404, detail="readings not built yet")
    return _snapshot_response(request, payload)


app.include_router(router)
app.include_router(router, prefix="/api")

_default_openapi = app.openapi


def _documented_openapi() -> dict:
    return install_header_components(_default_openapi())


app.openapi = _documented_openapi

# AWS Lambda entry point (container image; Function URL / CloudFront origin).
handler = Mangum(app, lifespan="off")
