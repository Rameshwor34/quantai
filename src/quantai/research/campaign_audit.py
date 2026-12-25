"""Independent reconciliation of local campaign grids, trial logs and saved returns.

The audit never trains or changes artifacts. It distinguishes byte integrity,
arithmetic consistency, and the absence of a complete corrected campaign.
"""

from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.metrics import cagr, cvar_historical, max_drawdown, sharpe
from quantai.research.replay import RECEIPT, verify_replay
from quantai.validate.inputs import finite_matrix
from quantai.validate.trials import TrialLog

BASELINES = {"buy_and_hold", "one_over_n", "momentum"}
UNIVERSES = ("pit", "surv")
SPLITS = ("pwf", "kfold")


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def _load(folder: Path, name: str) -> dict:
    def unique(pairs):
        out = {}
        for k, v in pairs:
            require(k not in out, f"duplicate JSON key: {name}/{k}")
            out[k] = v
        return out

    def nonfinite(value):
        raise ValueError(f"nonfinite JSON constant: {name}/{value}")

    p = folder / name
    require(p.is_file() and not p.is_symlink() and p.stat().st_size < 20 * 1024 * 1024,
            f"missing/invalid aggregate: {name}")
    obj = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=nonfinite)
    require(isinstance(obj, dict), f"expected JSON object: {name}")
    return obj


def _key(c: dict) -> str:
    return "|".join(str(c[k]) for k in ("model", "universe", "splitter", "cost_bps", "seed"))


def audit_grid(folder: Path, summary: dict, log: TrialLog) -> tuple[dict, dict]:
    protocol = summary["protocol"]
    models, costs, seeds = protocol["models"], protocol["lab_cost_bps"], protocol["seeds"]
    for name, values in (("models", models), ("costs", costs), ("seeds", seeds)):
        require(bool(values) and len(values) == len(set(values)), f"invalid protocol {name}")
    expected = {"|".join(map(str, v)) for v in product(models, UNIVERSES, SPLITS, costs, seeds)}
    expected_logged = {key for key in expected if key.split("|")[0] not in BASELINES or key.split("|")[2] == "pwf"}
    records = log.records()
    ok, reason = log.verify(expected_count=protocol["trials_logged"])
    require(ok, reason)
    log_by_market = {m: {} for m in summary["markets"]}
    ids = set()
    for rec in records:
        cfg = rec["config"]
        market, key = cfg["market"], _key(cfg)
        require(market in log_by_market and key not in log_by_market[market] and rec["run_id"] not in ids,
                "duplicate or unexpected trial identity")
        ids.add(rec["run_id"])
        log_by_market[market][key] = rec
    require(all(set(r) == expected_logged for r in log_by_market.values()), "trial log grid incomplete")
    require(summary["runs"] == len(summary["markets"])*len(models)*len(SPLITS)*len(costs)*len(seeds),
            "public lab grid count differs from summary")
    panels = {}
    checks = {}
    for market, info in summary["markets"].items():
        frames = {k: pd.read_parquet(folder / f"trial_{k}_{market}.parquet").astype(float)
                  for k in ("gross", "net", "turnover")}
        net = frames["net"]
        require(set(net.columns) == expected and len(net.columns) == len(expected), f"{market}: return grid incomplete")
        for field, frame in frames.items():
            finite_matrix(frame, f"{market}/{field}")
            require(frame.index.equals(net.index) and frame.columns.equals(net.columns),
                    f"{market}: companion labels differ")
        require(len(net) == info["eval_days"] and isinstance(net.index, pd.DatetimeIndex),
                f"{market}: evaluation count/index differs")
        require(net.index[0].date().isoformat() == info["eval_start"] and
                net.index[-1].date().isoformat() == info["eval_end"], f"{market}: evaluation dates differ")
        require(pd.Timestamp(info["eval_end"]) < pd.Timestamp(info["holdout_start"]), f"{market}: overlapping evaluation/holdout")
        for rec in log_by_market[market].values():
            cfg = rec["config"]
            require(cfg["eval_start"] == info["eval_start"] and cfg["eval_end"] == info["eval_end"],
                    f"{market}: trial evaluation calendar differs")
        for model, universe, cost, seed in product(set(models) & BASELINES, UNIVERSES, costs, seeds):
            a, b = f"{model}|{universe}|pwf|{cost}|{seed}", f"{model}|{universe}|kfold|{cost}|{seed}"
            require(all(np.array_equal(frame[a].to_numpy(), frame[b].to_numpy()) for frame in frames.values()),
                    f"{market}: baseline aliases differ")
        panels[market] = (frames, log_by_market[market], info)
        checks[market] = {"observations": len(net), "saved_configurations": len(net.columns),
                          "actual_logged_trials": len(log_by_market[market]), "baseline_aliases_exact": True}
    return checks, panels


def audit_arithmetic(panels: dict, *, current_version: bool) -> dict:
    """Recompute aggregate trial metrics from float32 saved returns (bounded tolerance)."""
    findings = {}
    for market, (frames, records, info) in panels.items():
        net, gross, turns = frames["net"], frames["gross"], frames["turnover"]
        cost = gross - net
        require(float(turns.min().min()) >= -1e-10, f"{market}: negative turnover")
        require(float(cost.min().min()) >= -1e-7, f"{market}: net exceeds gross beyond float32 tolerance")
        ppy = float(info["periods_per_year"])
        require(math.isfinite(ppy) and ppy > 0, "invalid annualization")
        deltas = {k: 0.0 for k in ("sharpe", "gross_sharpe", "cagr", "cvar_95", "total_cost", "max_drawdown")}
        for key, rec in records.items():
            a, b = net[key], gross[key]
            recomputed = {"sharpe": sharpe(a, ppy), "gross_sharpe": sharpe(b, ppy), "cagr": cagr(a, ppy),
                          "cvar_95": cvar_historical(a), "total_cost": float(cost[key].sum()),
                          "max_drawdown": max_drawdown(a)}
            for name, value in recomputed.items():
                recorded = float(rec["metrics"][name])
                require(math.isfinite(recorded) and math.isfinite(value), f"{market}: nonfinite {name}")
                error = abs(value-recorded)
                deltas[name] = max(deltas[name], error)
                if current_version or name != "max_drawdown":
                    require(math.isclose(value, recorded, rel_tol=5e-5, abs_tol=5e-6),
                            f"{market}: metric mismatch {key}/{name}: {error:.6g}")
        findings[market] = {"metrics_recomputed": len(records), "max_absolute_error": deltas,
                            "cost_accounting_checked": True,
                            "historical_drawdown_diagnostic_only": not current_version}
    return findings


def audit_campaign(folder: Path, *, require_receipt: bool = False) -> dict:
    summary = _load(folder, "campaign_summary.json")
    hypotheses = _load(folder, "hypotheses.json")
    holdout = _load(folder, "holdout.json")
    ladder = _load(folder, "ladder.json")
    markets = set(summary["markets"])
    require(markets and set(holdout["markets"]) == markets and set(ladder["markets"]) == markets, "market set mismatch")
    for k in ("H1", "H2", "spa", "verdict_gate"):
        require(markets <= set(hypotheses[k]), f"missing market in {k}")
    protocol = summary["protocol"]
    require(hypotheses["trial_count"] == protocol["trials_logged"] + protocol.get("prior_trials_counted", 0),
            "trial penalization count mismatch")
    log = TrialLog(folder / "trials.jsonl")
    grids, panels = audit_grid(folder, summary, log)
    is_current = protocol.get("campaign_version") == "label-safe-development-v2"
    warnings = []
    if is_current:
        require(protocol["development_tail_excluded"] == protocol["label_horizon_days"], "missing holdout guard")
        for market, row in summary["markets"].items():
            require(row["excluded_boundary_starts"] == protocol["label_horizon_days"], f"{market}: cutoff metadata mismatch")
    else:
        warnings.append("Historical protocol lacks the corrected label-safe development marker.")
    for market, h in holdout["markets"].items():
        info = summary["markets"][market]
        require(h["start"] == info["holdout_start"] and h["end"] == info["holdout_end"] and
                h["n_days"] == info["holdout_days"], f"{market}: holdout metadata mismatch")
        if not h.get("opened_once", False):
            require(bool(h.get("reopened_reason")), f"{market}: reopened holdout needs reason")
        if summary["data"] == "synthetic" and "real-data" in str(h.get("data_note", "")).lower():
            warnings.append(f"{market}: synthetic holdout note incorrectly says real-data; do not publish uncorrected note.")
    receipted = (folder / RECEIPT).is_file()
    require(receipted or not require_receipt, "campaign receipt required")
    replay = verify_replay(folder) if receipted else None
    if replay:
        require(replay["status"] == "complete" and replay["revision"].startswith(summary["git_commit"]),
                "campaign commit/receipt mismatch")
    return {"scope": "local campaign arithmetic and artifact identity, not scientific validation",
            "campaign_version": protocol.get("campaign_version", "historical"),
            "git_commit": summary["git_commit"], "receipted": receipted,
            "checks": grids, "arithmetic": audit_arithmetic(panels, current_version=is_current),
            "trial_log_head": log.records()[-1]["hash"], "trial_count": len(log.records()), "warnings": warnings}
