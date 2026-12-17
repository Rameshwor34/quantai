"""FastAPI application for QuantAI.

Routes (also mounted under /api for CloudFront):
  GET  /health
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

import os

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum

from quantai_api import __version__
from quantai_api.schemas import (
    HealthResponse,
    MineRequest,
    PortfolioRequest,
    RunRequest,
    RunResponse,
)
from quantai_api.service import (
    ReturnsSetNotFound,
    RunNotFound,
    lookup_run,
    optimise_portfolio,
    simulate_mine,
)
from quantai_api.store import WebStore, default_store

DISCLAIMER = "Research and education only. Not financial advice. No live trading or mining."

app = FastAPI(
    title="QuantAI API",
    version=__version__,
    description="Evidence-first quant research platform (roadmap F7). " + DISCLAIMER,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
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


def _index(request: Request) -> dict:
    try:
        return _store(request).index()
    except Exception:  # noqa: BLE001
        return {"runs": [], "protocol": {}}


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    idx = _index(request)
    proto = idx.get("protocol", {})
    return HealthResponse(
        status="ok",
        runs=len(idx.get("runs", [])),
        trials=int(proto.get("trials_logged", 0) or 0),
    )


@router.post("/runs", response_model=RunResponse)
def create_run(req: RunRequest, request: Request) -> RunResponse:
    try:
        run_id = lookup_run(_store(request), req)
    except RunNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RunResponse(run_id=run_id)


@router.get("/runs/{run_id}")
def get_run(run_id: str, request: Request) -> JSONResponse:
    payload = _store(request).get_run(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return JSONResponse(payload)


@router.post("/portfolio/optimise")
def portfolio_optimise(req: PortfolioRequest, request: Request) -> JSONResponse:
    try:
        payload = optimise_portfolio(_store(request), req)
    except ReturnsSetNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(payload)


@router.post("/mine/simulate")
def mine_simulate(req: MineRequest) -> JSONResponse:
    try:
        payload = simulate_mine(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(payload)


@router.get("/btcx/metrics")
def btcx_metrics(request: Request) -> JSONResponse:
    payload = _store(request).btcx_metrics()
    if payload is None:
        raise HTTPException(status_code=404, detail="BTC-X metrics not built yet")
    return JSONResponse(payload)


@router.get("/hypotheses")
def hypotheses(request: Request) -> JSONResponse:
    payload = _store(request).hypotheses()
    if payload is None:
        raise HTTPException(status_code=404, detail="hypotheses not built yet")
    return JSONResponse(payload)


@router.get("/readings")
def readings(request: Request) -> JSONResponse:
    payload = _store(request).readings()
    if payload is None:
        raise HTTPException(status_code=404, detail="readings not built yet")
    return JSONResponse(payload)


app.include_router(router)
app.include_router(router, prefix="/api")

# AWS Lambda entry point (container image; Function URL / CloudFront origin).
handler = Mangum(app, lifespan="off")
