"""Deterministic aggregate research witness over three pinned synthetic panels.

No OOS model selection, investment recommendations, or real-market validation.
The report deliberately labels every comparison exploratory and unadjusted.
"""
from __future__ import annotations

import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio.allocation import allocation_oos_summary, allocation_plan, replay_allocation
from quantai.portfolio.forecast import drawdown_episodes, forecast_diagnostics
from quantai.portfolio.tail_benchmarks import (
    exact_coverage_test,
    exact_hit_clustering,
    joint_var_es_score,
    paired_joint_score_comparison,
    stress_pnl_attribution,
    tail_model_forecasts,
)

PANEL_HASHES = {
    "crypto_majors": "f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9",
    "equity_sectors": "94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c",
    "multi_asset": "9dfc09efc7759e42fec3b4a77ff336715d6dc1b23e56ffd1ced1d6ba7efac70c",
}

# Protocol constants, fixed before running. All forecasts have the same common
# evaluation clock, despite the two distinct estimation window lengths.
PROTOCOL = {
    "forecast_windows": [60, 120],
    "alphas": [.90, .95],
    "evaluation_warmup": 120,
    "ewma_decay": .94,
    "bootstrap": {"block_len": 10, "n_boot": 250, "seed": 42, "level": .95},
    "allocation_methods": ["equal_weight", "inverse_volatility", "hrp"],
    "allocation_lookback": 120, "rebalance_every": 30,
    "bounds": [0., .4], "cost_scenarios_bps": [0., 10., 25.],
    "allocation_summary_alpha": .95,
    "stress_notional": 1000., "stress_unit": "hypothetical currency units",
    "stress_scenarios": {"uniform_drop": -.10, "first_asset_drop": -.20, "other_assets": .02},
}


def load_pinned_panel(root: Path, panel_id: str) -> tuple[pd.DataFrame, dict]:
    """Verify the raw bytes before decoding and validate exact panel metadata."""
    if panel_id not in PANEL_HASHES:
        raise ValueError("panel is not in the pinned synthetic manifest")
    raw = (root / f"{panel_id}.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != PANEL_HASHES[panel_id]:
        raise ValueError(f"pinned panel checksum mismatch: {panel_id}")
    data = json.loads(raw)
    if data["id"] != panel_id or list(data["returns"]) != data["assets"]:
        raise ValueError("pinned panel metadata inconsistent")
    idx = pd.to_datetime(data["dates"], errors="raise")
    x = pd.DataFrame(data["returns"], index=idx)
    if (len(x) != data["n_obs"] or not idx.is_unique or not idx.is_monotonic_increasing
            or not np.isfinite(x.to_numpy(dtype=float)).all()):
        raise ValueError("invalid pinned panel observations")
    return x, {"panel_id": panel_id, "sha256": digest, "n_observations":len(x),
               "assets":list(x.columns), "periods_per_year": data["periods_per_year"],
               "source": "committed synthetic panel; exact bytes checked"}


def _score_record(f: pd.DataFrame, alpha: float) -> dict:
    """Keep unsupported FZ0 domain explicit without dropping dates."""
    stats = {"coverage":exact_coverage_test(f,alpha=alpha),
             "clustering":exact_hit_clustering(f,alpha=alpha),
             "quantile_and_es_identification":forecast_diagnostics(f,alpha=alpha)}
    unsupported = int((f["es"] <= 0).sum())
    stats["fz0"] = ({"status":"unsupported_domain", "n_nonpositive_es":unsupported,
                     "mean":None}
                    if unsupported else
                    {"status":"computed", "n_nonpositive_es":0,
                     "mean":float(joint_var_es_score(f,alpha=alpha).mean())})
    return stats


def forecast_report(x: pd.DataFrame) -> list[dict]:
    """Predeclared comparison grid on a date-matched equal-weight return stream."""
    r = x.mean(axis=1)
    clock = r.index[PROTOCOL["evaluation_warmup"]:]
    rows=[]
    for window in PROTOCOL["forecast_windows"]:
        for alpha in PROTOCOL["alphas"]:
            a=tail_model_forecasts(r,window=window,alpha=alpha,method="historical").loc[clock]
            b=tail_model_forecasts(r,window=window,alpha=alpha,method="ewma_normal",
                                   decay=PROTOCOL["ewma_decay"]).loc[clock]
            ma,mb=_score_record(a,alpha),_score_record(b,alpha)
            if ma["fz0"]["status"] == mb["fz0"]["status"] == "computed":
                paired=paired_joint_score_comparison(a,b,alpha=alpha,**PROTOCOL["bootstrap"])
                paired["status"]="computed"
            else:
                paired={"status":"unsupported_domain","mean_first_minus_second":None,
                        "reason":"at least one model had nonpositive ES on the common clock"}
            rows.append({"window":window,"alpha":alpha,"n":len(clock),
                         "evaluation_start":clock[0].isoformat(),"evaluation_end":clock[-1].isoformat(),
                         "historical":ma,"ewma_normal":mb,"paired_fz0":paired})
    return rows


def _drawdown_report(path: pd.DataFrame) -> dict:
    episodes=drawdown_episodes(path["net_return"])
    return {"episodes":len(episodes), "recovered":int(episodes["recovered"].sum()),
            "right_censored":int((episodes["recovered"] == False).sum()),  # noqa: E712
            "longest_duration_observations":int(episodes["duration_observations"].max()) if len(episodes) else 0,
            "worst_depth":float(episodes["depth"].min()) if len(episodes) else 0.}


def allocation_report(x: pd.DataFrame) -> list[dict]:
    """Fixed policies and friction scenarios on one common evaluation clock."""
    start=x.index[PROTOCOL["evaluation_warmup"]]
    rows=[]
    for method in PROTOCOL["allocation_methods"]:
        plan=allocation_plan(x, lookback=PROTOCOL["allocation_lookback"],
                             rebalance_every=PROTOCOL["rebalance_every"], evaluation_start=start,
                             method=method,bounds=tuple(PROTOCOL["bounds"]))
        for cost in PROTOCOL["cost_scenarios_bps"]:
            replay=replay_allocation(x,plan,cost_bps=cost)
            path=replay["path"]
            summary=allocation_oos_summary(replay,alpha=PROTOCOL["allocation_summary_alpha"])
            summary["evaluation_start"]=summary["evaluation_start"].isoformat()
            summary["evaluation_end"]=summary["evaluation_end"].isoformat()
            # Cross-check wealth compounding, friction accounting and closing weights.
            nav_error=float(np.max(np.abs(np.cumprod(1+path.net_return)-path.nav)))
            friction_error=float(np.max(np.abs(path.cost-path.gross_traded*cost/10000)))
            live=replay["closing_weights"].loc[path.nav>0]
            weight_error=float(np.max(np.abs(live.sum(axis=1)-1))) if len(live) else 0.
            if max(nav_error,friction_error,weight_error)>1e-8:
                raise ArithmeticError("allocation aggregate reconciliation failed")
            rows.append({"method":method,"scheduled_rebalances":len(plan.targets),
                         "executed_rebalances":int(path.rebalance.sum()),
                         "gross_turnover_sum":float(path.gross_turnover.sum()),
                         "mean_target_effective_assets":float(plan.audit.effective_assets.mean()),
                         "summary":summary,"drawdowns":_drawdown_report(path),
                         "reconciliation":{"nav_max_abs_error":nav_error,"friction_max_abs_error":friction_error,
                                           "closing_weight_sum_max_abs_error":weight_error}})
    return rows


def stress_report(x: pd.DataFrame) -> dict:
    """Same fixed equal-asset weights, not a fit with OOS information."""
    s=PROTOCOL["stress_scenarios"]
    shocks=pd.DataFrame([[s["uniform_drop"]]*len(x.columns),
                         [s["first_asset_drop"]]+[s["other_assets"]]*(len(x.columns)-1)],
                        columns=x.columns,index=["uniform_drop","first_asset_drop"])
    weights=pd.Series(1/len(x.columns),index=x.columns)
    components, totals=stress_pnl_attribution(weights,shocks,notional=PROTOCOL["stress_notional"],
                                              unit=PROTOCOL["stress_unit"])
    return {"weights":weights.to_dict(),"shock_fractions":shocks.to_dict(orient="index"),
            "pnl_components":components.to_dict(orient="index"),"totals":totals.to_dict(orient="index")}


def aggregate_risk_benchmark(panel_root: Path) -> dict:
    """Build versioned, provenance-bearing JSON data without writing files."""
    panels=[]
    for panel_id in PANEL_HASHES:
        x, provenance=load_pinned_panel(panel_root,panel_id)
        panels.append({"provenance":provenance,"forecast_comparisons":forecast_report(x),
                       "allocation_scenarios":allocation_report(x),"stress":stress_report(x)})
    return {
        "report_version":"1.0.0","protocol":PROTOCOL,
        "protocol_sha256":hashlib.sha256(json.dumps(PROTOCOL,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        "dependency_versions":{name:version(name) for name in ("numpy","pandas","scipy","scikit-learn")},
        "scope":"exploratory synthetic research only; no investment advice, no winner selected",
        "inference":"Multiple comparisons are unadjusted and exploratory. IID coverage and exchangeable adjacency references may fail under dependency; paired circular block percentile intervals are descriptive conditional on the forecasts, not joint significance tests.",
        "hypothetical_execution":"start with unit cash; trade before each observation return; proportional costs on all purchases and sales including entry; no market impact, taxes or slippage",
        "panels":panels,
    }
