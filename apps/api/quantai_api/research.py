"""Bounded diagnostics on immutable public synthetic panels or hypothetical scenarios."""
from __future__ import annotations

import csv
import io

import pandas as pd

from quantai.mine.diagnostics import operating_cost_scenario, sensitivity_sweep
from quantai.portfolio.forecast import (
    bootstrap_forecast_diagnostics,
    coverage_diagnostics,
    drawdown_episodes,
    forecast_diagnostics,
    rolling_loss_forecasts,
)
from quantai_api.schemas import (
    DrawdownRequest,
    ForecastBootstrapRequest,
    ForecastRequest,
    MineOperatingRequest,
    MineSensitivityRequest,
)
from quantai_api.service import ReturnsSetNotFound, clean_json
from quantai_api.store import WebStore


def _panel(store: WebStore, req: DrawdownRequest) -> tuple[pd.Series, dict]:
    panel = store.synthetic_panel(req.returns_set)
    if panel is None:
        raise ReturnsSetNotFound("approved synthetic returns panel not found")
    data, digest = panel
    returns = data.mean(axis=1)
    basis = {
        "returns_set": req.returns_set, "synthetic": True, "canonical_json_sha256": digest,
        "n_assets": len(data.columns), "n_obs": len(data),
        "start": data.index[0].date().isoformat(), "end": data.index[-1].date().isoformat(),
        "portfolio": "fixed equal-weight daily rebalancing; before costs; no full-sample optimisation",
        "units": "signed simple-return fractions, positive loss for forecasts",
        "scope": "educational synthetic data only, not empirical market performance",
    }
    return returns, basis


def _forecasts(store: WebStore, req: ForecastRequest) -> tuple[pd.DataFrame, dict]:
    returns, basis = _panel(store, req)
    result = rolling_loss_forecasts(returns, window=req.window, alpha=req.alpha)
    basis.update({
        "window": req.window, "alpha": req.alpha, "horizon_observations": 1,
        "evaluation_start": result.index[0].date().isoformat(),
        "evaluation_end": result.index[-1].date().isoformat(),
        "method": "preceding-window empirical quantile and fractionally weighted expected shortfall",
    })
    return result, basis


def forecast_summary(store: WebStore, req: ForecastRequest) -> dict:
    result, basis = _forecasts(store, req)
    return {
        "basis": basis, "coverage": coverage_diagnostics(result, alpha=req.alpha),
        "scores": forecast_diagnostics(result, alpha=req.alpha),
        "note": "Strict exceedances and ties are separate; ES identification moment is descriptive, not a significance test.",
    }


def forecast_bootstrap(store: WebStore, req: ForecastBootstrapRequest) -> dict:
    result, basis = _forecasts(store, req)
    return {
        "basis": basis, "seed": req.seed,
        "bootstrap": bootstrap_forecast_diagnostics(
            result, alpha=req.alpha, block_len=req.block_len, n_boot=req.n_boot, level=req.level, seed=req.seed,
        ),
        "note": "Circular block percentile intervals conditional on stored forecasts; no retraining or guaranteed coverage.",
    }


def portfolio_drawdowns(store: WebStore, req: DrawdownRequest) -> dict:
    returns, basis = _panel(store, req)
    episodes = drawdown_episodes(returns)
    rows = []
    for record in episodes.to_dict("records"):
        for field in ("peak", "start", "trough", "recovery"):
            value = record[field]
            record[field] = None if pd.isna(value) else value.date().isoformat()
        rows.append(record)
    return clean_json({
        "basis": basis,
        "episode_count": len(rows),
        "recovered_count": sum(row["recovered"] for row in rows),
        "episodes": rows,
        "note": "Initial NAV is one; absent recovery date denotes right censoring. Durations count observations; depths are negative.",
    })


def operating(req: MineOperatingRequest) -> dict:
    result = operating_cost_scenario(**req.model_dump())
    return clean_json(result | {
        "assumptions": req.model_dump() | {"fee_share": 0.011, "pool_fee": 0.01},
        "limitations": "Idle rig draws zero power; excludes capital expense, taxes and idle power. No operational recommendation.",
    })


def sensitivity(req: MineSensitivityRequest) -> dict:
    variants = {name: v.model_dump(exclude_unset=True) for name, v in req.variants.items()}
    result = sensitivity_sweep(baseline=req.baseline.model_dump(), variants=variants)
    return clean_json(result | {
        "path_months": req.baseline.horizon_months * req.baseline.n_paths * (len(variants) + 1),
        "seed": req.baseline.seed,
        "scope": "Conditional scenario differences only; no market probability validation or capital recommendation.",
    })


def forecast_csv(store: WebStore, req: ForecastRequest) -> str:
    summary = forecast_summary(store, req)
    basis, coverage, scores = (summary[k] for k in ("basis", "coverage", "scores"))
    # Fixed fields; no user-provided text or raw rows in the spreadsheet.
    row = {k: basis[k] for k in (
        "returns_set", "synthetic", "canonical_json_sha256", "n_assets", "window", "alpha",
        "evaluation_start", "evaluation_end",
    )}
    row.update({k: coverage[k] for k in ("n", "nominal_rate", "strict_hits", "ties", "strict_rate", "weak_rate")})
    row.update({k: scores[k] for k in ("mean_pinball", "mean_es_residual", "mean_upper_excess")})
    row["scope"] = "synthetic equal-weight historical forecast diagnostics only"
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(row), lineterminator="\n")
    writer.writeheader()
    writer.writerow(row)
    return output.getvalue()
