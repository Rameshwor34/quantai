"""Service layer: look up precomputed runs, small portfolio optimisations, miner simulation."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

from quantai.mine.simulator import simulate_miner
from quantai.portfolio.risk import risk_analysis
from quantai_api.schemas import MineRequest, PortfolioRequest, RunRequest
from quantai_api.store import WebStore

PERIODS_PER_YEAR = {"equity_sectors": 252.0, "multi_asset": 252.0, "crypto_majors": 365.0}


class RunNotFound(LookupError):
    pass


class ReturnsSetNotFound(LookupError):
    pass


def clean_json(obj: Any) -> Any:
    """Convert numpy / pandas values to JSON-safe Python types."""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [clean_json(v) for v in obj.tolist()]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    return obj


def lookup_run(store: WebStore, req: RunRequest) -> str:
    run_id = store.find_run(req.universe, req.model, req.splitter, req.cost_bps, req.seed)
    if run_id is None:
        raise RunNotFound(
            "run not found in the precomputed demo grid. The public demo serves precomputed runs only."
        )
    return run_id


def optimise_portfolio(store: WebStore, req: PortfolioRequest) -> dict:
    returns = store.returns_set(req.returns_set)
    if returns is None:
        raise ReturnsSetNotFound(f"unknown returns_set: {req.returns_set}")
    ppy = PERIODS_PER_YEAR.get(req.returns_set, 252.0)
    try:
        analysis = risk_analysis(
            returns,
            req.method,
            alpha=float(req.alpha),
            bounds=(float(req.bounds[0]), float(req.bounds[1])),
            periods_per_year=ppy,
            include_heatmap=False,
        )
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    analysis["config"]["returns_set"] = req.returns_set
    analysis["returns_set"] = req.returns_set
    return clean_json(analysis)


def simulate_mine(req: MineRequest) -> dict:
    result = simulate_miner(
        price=float(req.price),
        difficulty=float(req.difficulty),
        tariff=float(req.tariff),
        rig=req.rig,
        subsidy=req.subsidy,
        volatility=float(req.volatility),
        drift=float(req.drift),
        horizon_months=int(req.horizon_months),
        n_paths=int(req.n_paths),
        halving_month=int(req.halving_month),
        seed=int(req.seed),
    )
    return clean_json(result)


def data_info(store: WebStore) -> dict:
    idx = store.index()
    proto = idx.get("protocol", {})
    return {
        "trials": int(proto.get("trials_logged", 0)),
        "data_dir": str(store.base),
        "data_exists": bool((Path(store.base) / "index.json").exists()),
    }
