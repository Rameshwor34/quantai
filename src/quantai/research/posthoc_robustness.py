"""Post-hoc robustness diagnostics of two independently pinned synthetic replays.

No heldout labels, new fitting or registered hypothesis decisions. The statistic
is the mean of paired seed-specific Sharpes, with synchronous resampling of
calendar rows across both strategies and all seeds. Three block sizes are
reported, never selected according to their result.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.research.campaign_audit import _load, audit_arithmetic, audit_grid, require
from quantai.research.replay import verify_replay
from quantai.validate.bootstrap import circular_block_index_matrix
from quantai.validate.regime import HIGH, LOW, WARMUP, volatility_regimes
from quantai.validate.robustness import holm_adjust, monte_carlo_tail_interval
from quantai.validate.trials import TrialLog

PINS = {
    "equities": "97c23455ac26dce7a9755f90ae40d3ac3b6010b03ebdddd0b68793a6e1453f2f",
    "crypto": "4c14f1149e0ea349925e202f23b4e87bb4f749e2e3dd5ed729d053c7aec9ed8c",
}
SEEDS = (42, 43, 44)
BLOCK_LENGTHS = (5, 11, 21)
N_BOOT = 999
BOOT_SEED = 42
HONEST_COST = 5
H2_MODELS = ("ridge", "lightgbm", "lstm")
INFLUENCE_BLOCK = 63


def _digest(obj: dict) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read_replay(folder: Path, market: str) -> tuple[dict, dict]:
    """Pin replay receipt, verify full output inventory, then admit development matrices."""
    if market not in PINS:
        raise ValueError("unknown pinned replay market")
    receipt = verify_replay(folder, expected_sha256=PINS[market])
    summary = _load(folder, "campaign_summary.json")
    p = summary["protocol"]
    require(receipt["status"] == "complete" and summary["data"] == "synthetic", "synthetic completed replay required")
    require(set(summary["markets"]) == {market}, "market mismatch")
    require(receipt["revision"].startswith(summary["git_commit"]), "receipt revision mismatch")
    require(p["campaign_version"] == "label-safe-development-v2"
            and p["development_tail_excluded"] == p["label_horizon_days"], "corrected protocol required")
    require(tuple(p["seeds"]) == SEEDS and p["honest_cost_bps"] == HONEST_COST, "seed/cost protocol mismatch")
    require(p["honest_cost_model"] == {"fee_bps":1.5,"half_spread_bps":3.5,"impact_kappa":.1,
                                      "capital":1e9,"require_impact_inputs":False}, "unexpected honest cost model")
    grid, panels = audit_grid(folder, summary, TrialLog(folder/"trials.jsonl"))
    arithmetic = audit_arithmetic(panels, current_version=True)
    return panels[market], {
        "market": market, "receipt_sha256": PINS[market], "revision": receipt["revision"],
        "grid": grid[market], "arithmetic": arithmetic[market],
        "eval_start": summary["markets"][market]["eval_start"],
        "eval_end": summary["markets"][market]["eval_end"],
        "holdout_start_metadata_only": summary["markets"][market]["holdout_start"],
    }


def _paired(a: pd.DataFrame, b: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    if not a.index.equals(b.index) or not a.columns.equals(b.columns) or tuple(a.columns) != SEEDS:
        raise ValueError("identical ordered calendar and three seed labels required")
    if not a.index.is_unique or not a.index.is_monotonic_increasing or len(a) < 2:
        raise ValueError("need unique increasing calendar")
    x, y = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("nonfinite return vectors")
    return x, y


def _sharpe(arr: np.ndarray, ppy: float) -> np.ndarray:
    # Rows are calendar; seed dimension is last. Batch draws optionally precede.
    axis = -2
    mean, std = arr.mean(axis=axis), arr.std(axis=axis, ddof=1)
    return np.divide(mean*np.sqrt(ppy), std, out=np.zeros_like(mean), where=std>1e-15)


def _gap(x: np.ndarray, y: np.ndarray, ppy: float) -> np.ndarray:
    return (_sharpe(x, ppy)-_sharpe(y, ppy)).mean(axis=-1)


def paired_seed_block_inference(a: pd.DataFrame, b: pd.DataFrame, *, ppy: float, block_len: int,
                                n_boot: int = N_BOOT) -> dict:
    """Null-centered, two-sided paired block-bootstrap test, approximate not exact.

    For each draw sample exactly n dates in circular blocks and use the same
    indices for all six strategy/seed series. The null distribution is centered
    at observed gap; no null model is refitted. Seed count is not time sample size.
    """
    x, y = _paired(a, b)
    if not np.isfinite(ppy) or ppy <= 0 or not 1 <= block_len < len(x) or n_boot < 10:
        raise ValueError("invalid resampling settings")
    observed = float(_gap(x, y, ppy))
    rng = np.random.default_rng(BOOT_SEED)
    indices = circular_block_index_matrix(len(x), block_len, n_boot, rng)
    gaps = np.concatenate([_gap(x[ii], y[ii], ppy) for ii in np.array_split(indices, max(1, n_boot//32))])
    tail = int((np.abs(gaps-observed) >= abs(observed)).sum())
    mc = monte_carlo_tail_interval(tail, n_boot)
    return {
        "observations": len(x), "seed_repetitions": len(SEEDS), "block_len": block_len,
        "gap": observed, "individual_seed_gaps": [float(v) for v in _sharpe(x, ppy)-_sharpe(y, ppy)],
        "ci_low": float(np.quantile(gaps,.025)), "ci_high": float(np.quantile(gaps,.975)),
        "null_centered_two_sided_p_plus_one": mc["plus_one"],
        "monte_carlo_tail_interval": [mc["ci_low"], mc["ci_high"]], "draws": n_boot,
    }


def _series(frame: pd.DataFrame, model: str, split: str, cost: int = HONEST_COST) -> pd.DataFrame:
    columns = [f"{model}|pit|{split}|{cost}|{seed}" for seed in SEEDS]
    out = frame.loc[:,columns].copy()
    out.columns = SEEDS
    return out


def _subperiods(a: pd.DataFrame, b: pd.DataFrame, proxy: pd.Series, ppy: float) -> dict:
    x, y = _paired(a,b)
    if not proxy.index.equals(a.index):
        raise ValueError("regime proxy must use the matched calendar")
    labels = volatility_regimes(proxy, window=21, min_history=42)
    def stats(mask):
        n = int(mask.sum())
        return {"observations": n, "gap": float(_gap(x[mask],y[mask],ppy)) if n >= 2 else None}
    years = {str(year):stats(a.index.year==year) for year in sorted(set(a.index.year))}
    regimes = {name:stats(labels.to_numpy()==name) for name in (HIGH, LOW, WARMUP)}
    observed = float(_gap(x,y,ppy))
    influence = []
    for start in range(0,len(a),INFLUENCE_BLOCK):
        end = min(start+INFLUENCE_BLOCK,len(a))
        mask = np.ones(len(a), dtype=bool)
        mask[start:end] = False
        influence.append({"start":a.index[start].date().isoformat(), "end":a.index[end-1].date().isoformat(),
                          "gap":float(_gap(x[mask],y[mask],ppy))})
    vals = [v["gap"] for v in influence]
    return {
        "years":years, "regimes":regimes, "regime_proxy":"causal rolling vol of synthetic PIT buy-and-hold gross",
        "leave_63_bar_block_out":influence, "influence_range":[min(vals),max(vals)],
        "largest_absolute_change":max(abs(v-observed) for v in vals),
    }


def _accounting(frames: dict, model: str, split: str, ppy: float) -> dict:
    gross, net, turnover = [_series(frames[k],model,split) for k in ("gross","net","turnover")]
    cost = gross-net
    per_seed = []
    for seed in SEEDS:
        per_seed.append({
            "seed":seed, "gross_mean_annual":float(gross[seed].mean()*ppy),
            "net_mean_annual":float(net[seed].mean()*ppy), "cost_mean_annual":float(cost[seed].mean()*ppy),
            "cost_sum":float(cost[seed].sum()), "turnover_sum":float(turnover[seed].sum()),
            "mean_identity_error":float((gross[seed].mean()-net[seed].mean()-cost[seed].mean())*ppy),
        })
    return {"per_seed":per_seed,"minimum_cost":float(cost.min().min()),"minimum_turnover":float(turnover.min().min())}


def audit_posthoc(folders: dict[str, Path]) -> dict:
    """Eight fixed contrasts (H1 plus three H2 models per market), every block size."""
    require(set(folders)==set(PINS), "both pinned markets required")
    sources = []
    comparisons = []
    for market in sorted(folders):
        (frames, _, info), provenance = read_replay(folders[market], market)
        sources.append(provenance)
        net = frames["net"]
        ppy = float(info["periods_per_year"])
        proxy = _series(frames["gross"],"buy_and_hold","pwf",0).mean(axis=1)
        specs = [("H1/lightgbm_minus_ridge","lightgbm","pwf","ridge","pwf")]
        specs += [(f"H2/{m}_kfold_minus_pwf",m,"kfold",m,"pwf") for m in H2_MODELS]
        for name, m1, s1, m2, s2 in specs:
            a,b = _series(net,m1,s1), _series(net,m2,s2)
            comparisons.append({
                "market":market, "contrast":name, "cost_bps":HONEST_COST,
                "inference":[paired_seed_block_inference(a,b,ppy=ppy,block_len=bl) for bl in BLOCK_LENGTHS],
                "subperiods":_subperiods(a,b,proxy,ppy),
                "accounting_a":_accounting(frames,m1,s1,ppy),
                "accounting_b":_accounting(frames,m2,s2,ppy),
            })
    # Same fixed family across both markets, adjustment repeated separately for each
    # sensitivity block size (not choosing a winning block after seeing results).
    for j, _ in enumerate(BLOCK_LENGTHS):
        raw = np.array([row["inference"][j]["null_centered_two_sided_p_plus_one"] for row in comparisons])
        adjusted = holm_adjust(raw)
        for row,p in zip(comparisons,adjusted,strict=True):
            row["inference"][j]["holm_eight_contrast_family"] = float(p)
    body = {
        "schema":"posthoc_synthetic_replay_robustness_v1",
        "evidence":"posthoc_development_only_synthetic_not_registered_or_prospective_market_evidence",
        "sources":sources,"comparisons":comparisons,"block_lengths":list(BLOCK_LENGTHS),
        "draws_per_length":N_BOOT,"resampling_seed":BOOT_SEED,
        "seed_repetitions_are_not_independent_dates":True,
        "inference_note":"Approximate centered circular-block test on frozen fitted paths; no refitting; descriptive sensitivity and Holm family for each length only.",
    }
    return {**body,"receipt_sha256":_digest(body)}
