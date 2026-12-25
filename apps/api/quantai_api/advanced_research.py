"""Research endpoints for pinned synthetic panels and bounded economic witnesses."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date

import numpy as np
import pandas as pd

from quantai.backtest.execution import ExecutionPolicy, execution_sensitivity
from quantai.mine.economic import (
    EconomicScenario,
    Maintenance,
    TariffChange,
    daily_ledger,
    paired_scenarios,
    summarize_ledger,
    synthetic_reward_witness,
)
from quantai.portfolio.forecast import coverage_diagnostics
from quantai.portfolio.tail_benchmarks import (
    exact_coverage_test,
    exact_hit_clustering,
    paired_joint_score_comparison,
    stress_pnl_attribution,
    tail_model_forecasts,
)
from quantai_api.research import _panel
from quantai_api.schemas import (
    CoverageStressRequest,
    EconomicScenarioRequest,
    ExecutionCapacityRequest,
    MineEconomicRequest,
    MinePairedEconomicRequest,
    RewardWitnessRequest,
    TailComparisonRequest,
)
from quantai_api.service import ReturnsSetNotFound, clean_json
from quantai_api.store import WebStore


def tail_compare(store: WebStore, req: TailComparisonRequest) -> dict:
    r, basis = _panel(store, req)
    first = tail_model_forecasts(r, window=req.window, alpha=req.alpha)
    second = tail_model_forecasts(r, window=req.window, alpha=req.alpha, method="ewma_normal", decay=req.decay)
    support = {
        name: {"n": len(f), "nonpositive_es": int((f.es <= 0).sum()), "ties": int((f.loss == f["var"]).sum())}
        for name, f in (("historical", first), ("ewma_normal", second))
    }
    supported = all(d["nonpositive_es"] == 0 for d in support.values())
    comparison = None
    if supported:
        comparison = paired_joint_score_comparison(
            first, second, alpha=req.alpha, block_len=req.block_len, n_boot=req.n_boot, level=req.level, seed=req.seed,
        )
    return clean_json({
        "version": "tail-comparison-v1", "basis": basis | {
            "evaluation_start": first.index[0].date().isoformat(),
            "evaluation_end": first.index[-1].date().isoformat(),
            "window": req.window, "alpha": req.alpha, "decay": req.decay, "seed": req.seed,
        },
        "support": support, "comparison": comparison, "comparison_available": supported,
        "coverage": {name: coverage_diagnostics(f, alpha=req.alpha)
                     for name, f in (("historical", first), ("ewma_normal", second))},
        "note": "FZ0 requires positive ES, no clipping or dropping. EWMA assumes zero mean and Gaussian tails. "
                "Lower score is better on identical synthetic observations; conditional intervals are descriptive.",
    })


def coverage_stress(store: WebStore, req: CoverageStressRequest) -> dict:
    r, basis = _panel(store, req)
    panel = store.synthetic_panel(req.returns_set)
    if panel is None:
        raise ReturnsSetNotFound("approved synthetic returns panel not found")
    frame, _ = panel
    forecasts = tail_model_forecasts(r, window=req.window, alpha=req.alpha)
    assets = list(frame.columns)
    if any(set(shock) != set(assets) for shock in req.shocks.values()):
        raise ValueError("each stress scenario must name every asset exactly once")
    scenarios = pd.DataFrame.from_dict(req.shocks, orient="index").loc[sorted(req.shocks), assets]
    weights = pd.Series(1 / len(assets), index=assets)
    components, summary = stress_pnl_attribution(weights, scenarios, notional=req.notional, unit="USD")
    return clean_json({
        "version": "coverage-stress-v1", "basis": basis | {
            "window": req.window, "alpha": req.alpha, "level": req.level, "notional_usd": req.notional,
            "evaluation_start": forecasts.index[0].date().isoformat(),
            "evaluation_end": forecasts.index[-1].date().isoformat(),
        },
        "coverage": exact_coverage_test(forecasts, alpha=req.alpha, level=req.level),
        "clustering": exact_hit_clustering(forecasts, alpha=req.alpha),
        "stress": [
            {"name": name, "shocks": req.shocks[name], "components_usd": components.loc[name].to_dict(),
             **summary.loc[name].to_dict()} for name in summary.index
        ],
        "note": "IID references are conditional and ties suppress p-values. Hypothetical additive stress shocks "
                "are not probabilities, feedback models or predictions.",
    })


def execution_capacity(store: WebStore, req: ExecutionCapacityRequest) -> dict:
    panel = store.synthetic_panel(req.returns_set)
    if panel is None:
        raise ReturnsSetNotFound("approved synthetic returns panel not found")
    frame, digest = panel
    if req.offset + req.observations > len(frame):
        raise ValueError("selected range exceeds committed synthetic observations")
    r = frame.iloc[req.offset:req.offset+req.observations]
    targets = pd.DataFrame(1 / len(r.columns), index=r.index, columns=r.columns)
    adv = pd.DataFrame(req.hypothetical_adv_usd, index=r.index, columns=r.columns)
    sigma = pd.DataFrame(req.hypothetical_daily_sigma, index=r.index, columns=r.columns)
    eligible = pd.DataFrame(True, index=r.index, columns=r.columns)
    policy = ExecutionPolicy(initial_cash=req.initial_cash, fee_bps=req.fee_bps, half_spread_bps=req.half_spread_bps,
                             impact_kappa=req.impact_kappa, turnover_limit=req.turnover_limit)
    rows = execution_sensitivity(targets, r, adv, sigma, eligible, policy, participation_limits=req.participation_limits)
    return clean_json({
        "version": "execution-capacity-v1", "synthetic": True, "canonical_json_sha256": digest,
        "start": r.index[0].date().isoformat(), "end": r.index[-1].date().isoformat(),
        "n_assets": len(r.columns), "assumptions": req.model_dump(), "scenarios": rows,
        "note": "Fixed equal-weight targets and hypothetical constant per-asset ADV/sigma, all assets eligible; "
                "prior-bar signals, no live execution, notionals in USD, no measured capacity.",
    })


def _scenario(req: EconomicScenarioRequest) -> EconomicScenario:
    values = req.model_dump(exclude={"tariff", "maintenance"})
    tariffs = tuple(TariffChange(date.fromisoformat(t.effective), t.usd_kwh) for t in req.tariff)
    maintenance = tuple(Maintenance(date.fromisoformat(m.day), m.unavailable_fraction, m.cost_usd)
                        for m in req.maintenance)
    return EconomicScenario(**values, tariff=tariffs, maintenance=maintenance)


def _witness(req: RewardWitnessRequest) -> tuple[date, np.ndarray, dict]:
    start = date.fromisoformat(req.start)
    values = synthetic_reward_witness(**req.model_dump(exclude={"start"}))
    # Explicit canonical binary encoding, independent of host endianness.
    digest = hashlib.sha256(values.astype("<f8").tobytes(order="C")).hexdigest()
    return start, values, {
        "generator": "synthetic-reward-witness-v1", "assumptions": req.model_dump(),
        "reward_matrix_sha256_f64le_c_order": digest, "synthetic": True,
        "note": "Hypothetical reward per TH/s/day; not a BTC price, difficulty or revenue forecast.",
    }


def economic(req: MineEconomicRequest) -> dict:
    start, rewards, basis = _witness(req.witness)
    result = daily_ledger(start, rewards, _scenario(req.scenario))
    return clean_json({
        "version": "daily-economic-v1", "basis": basis, "scenario": req.scenario.model_dump(),
        "summary": summarize_ledger(result),
        "energy_kwh_total": float(result.energy_kwh.sum()),
        "electricity_cost_usd_total": float(result.electricity_cost.sum()),
        "operating_cost_usd_total": float(result.operating_cost.sum()),
    })


def economic_pair(req: MinePairedEconomicRequest) -> dict:
    start, rewards, basis = _witness(req.witness)
    canonical = json.dumps(req.model_dump(), sort_keys=True, separators=(",", ":"), allow_nan=False)
    basis["configuration_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return clean_json({
        "version": "paired-daily-economic-v1", "basis": basis,
        "baseline_assumptions": req.baseline.model_dump(), "variant_assumptions": req.variant.model_dump(),
        **paired_scenarios(start, rewards, _scenario(req.baseline), _scenario(req.variant)),
    })


def economic_pair_csv(req: MinePairedEconomicRequest) -> str:
    data = economic_pair(req)
    basis = data["basis"]
    fields = {
        "version": data["version"], "synthetic": True,
        "reward_matrix_sha256_f64le_c_order": basis["reward_matrix_sha256_f64le_c_order"],
        "configuration_sha256": basis["configuration_sha256"],
        **basis["assumptions"],
        "baseline_npv_mean_usd": data["baseline"]["npv_usd"]["mean"],
        "variant_npv_mean_usd": data["variant"]["npv_usd"]["mean"],
        "paired_npv_delta_mean_usd": data["paired_npv_delta_usd"]["mean"],
        "paired_npv_delta_mc_se_usd": data["paired_npv_delta_usd"]["mc_standard_error"],
        "baseline_payback_censored": data["baseline"]["payback"]["right_censored_count"],
        "variant_payback_censored": data["variant"]["payback"]["right_censored_count"],
        "scope": "hypothetical accounting only",
    }
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(fields), lineterminator="\n")
    writer.writeheader()
    writer.writerow(fields)
    return buffer.getvalue()
