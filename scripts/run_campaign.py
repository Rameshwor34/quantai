#!/usr/bin/env python
"""Run the QuantAI research campaign (roadmap F7).

Usage:  python scripts/run_campaign.py                  # synthetic panels in data/raw/synthetic
        python scripts/run_campaign.py --data real      # real panels in data/raw/real (same schema)

What it does, per market (synthetic equities panel, synthetic crypto panel):
- Freezes the last 18 months as a holdout (sealed here, opened once at the end).
- Runs a full 2x2x2 Alpha Survival Ladder (split x universe x costs) for all six models
  and three seeds, with the listed costs (0/5/10/20 bps) for the Backtest Lab grid.
- Appends every distinct configuration to the hash-chained trial log.
- Evaluates pre-registered H1 (paired block bootstrap, SPA) and H2 (splitter inflation).
- Writes Lab runs, ladder data, hypotheses, the holdout result and a campaign summary
  under artifacts/.

Everything here is computed on SYNTHETIC data and is labelled as such. Research and
education only. Not financial advice. No live trading or mining.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.backtest.costs import CostModel  # noqa: E402
from quantai.backtest.engine import buy_and_hold_weights, equal_weight_weights, run_backtest  # noqa: E402
from quantai.backtest.ladder import LadderCell, ladder_loss_decomposition, verdict_gate  # noqa: E402
from quantai.backtest.metrics import validated_nav_path  # noqa: E402
from quantai.backtest.models import (  # noqa: E402
    ML_MODELS,
    MODEL_NAMES,
    cost_inputs,
    make_long_frame,
    mask_to_rebalance,
    momentum_scores,
    oof_to_scores_wide,
    run_ml_oof,
    scores_to_weights,
)
from quantai.chart_contract import CHART_SCHEMA, validate_gap_aware_chart  # noqa: E402
from quantai.config import (  # noqa: E402
    ARTIFACTS_DIR,
    DATA_DIR,
    DISCLAIMER,
    EMBARGO_FRAC,
    HOLDOUT_MONTHS,
    LABEL_HORIZON,
    RUNS_DIR,
    TRIALS_PATH,
)
from quantai.data.loaders import load_membership, load_price_panel  # noqa: E402
from quantai.data.pit import PointInTimeUniverse  # noqa: E402
from quantai.validate.bootstrap import mean_ci, paired_block_bootstrap_gap  # noqa: E402
from quantai.validate.dsr import deflated_sharpe_ratio  # noqa: E402
from quantai.validate.purge import Fold, RandomKFoldSplitter, freeze_holdout  # noqa: E402
from quantai.validate.spa import spa_test  # noqa: E402
from quantai.validate.trials import TrialLog  # noqa: E402

SEEDS = [42, 43, 44]
LAB_COSTS = [0, 5, 10, 20]
HONEST_COST_BPS = 5  # honest cell: fee 1.5 bps + half-spread 3.5 bps + impact (kappa 0.1, $1B)
BASELINES = ("buy_and_hold", "one_over_n", "momentum")
STRATEGY_MODELS = ("momentum", "ridge", "lightgbm", "lstm")

MARKETS: dict[str, dict] = {
    "equities": {
        "panel": "equities_panel.parquet",
        "membership": "equities_membership.parquet",
        "periods_per_year": 252,
        "title": "Equities — S&P 500-style point-in-time (synthetic)",
        "short": "Equities (PIT)",
    },
    "crypto": {
        "panel": "crypto_panel.parquet",
        "membership": "crypto_membership.parquet",
        "periods_per_year": 365,
        "title": "Crypto top-50 pairs — point-in-time (synthetic)",
        "short": "Crypto top-50",
    },
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def native(obj):
    """Convert numpy / pandas objects to JSON-safe Python types."""
    if isinstance(obj, dict):
        return {str(k): native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [native(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [native(v) for v in obj.tolist()]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, pd.Timestamp):
        return obj.date().isoformat()
    return obj


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(native(obj), fh, indent=1, allow_nan=False)


def git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() or None if out.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def make_run_id(market: str, model: str, splitter: str, cost_bps: int, seed: int) -> str:
    prefix = "eq" if market == "equities" else "cr"
    return f"{prefix}-{model}-{splitter}-c{int(cost_bps):02d}-s{int(seed)}"


def membership_mask(universe: PointInTimeUniverse | None, index: pd.DatetimeIndex, cols: list[str]) -> pd.DataFrame:
    """Boolean (date x ticker) frame: True where the ticker is listed (member) on that date."""
    if universe is None:
        return pd.DataFrame(True, index=index, columns=cols)
    idx = pd.DatetimeIndex(index).normalize()
    out = pd.DataFrame(False, index=index, columns=cols)
    for t in cols:
        col = np.zeros(len(idx), dtype=bool)
        for start, end in universe.intervals.get(str(t), []):
            stop = end if end is not None else idx.max() + pd.Timedelta(days=1)
            col |= np.asarray((idx >= start) & (idx <= stop))
        out[t] = col
    return out


def weekly_sample(obj: pd.Series, step: int = 5) -> tuple[list[str], list[float]]:
    n = len(obj)
    pos = list(range(0, n, step))
    if pos and pos[-1] != n - 1:
        pos.append(n - 1)
    return [pd.Timestamp(obj.index[i]).date().isoformat() for i in pos], [round(float(obj.iloc[i]), 6) for i in pos]


def cost_models() -> dict[int, CostModel]:
    out: dict[int, CostModel] = {}
    for c in LAB_COSTS:
        out[c] = CostModel.zero() if c == 0 else CostModel.from_bps(float(c))
    return out


# ---------------------------------------------------------------------------
# Per-market data preparation
# ---------------------------------------------------------------------------

# Market titles per real-data source (panels live in data/raw/<source>/ with the synthetic schema).
SOURCE_TITLES: dict[str, dict[str, str]] = {
    "real": {
        "equities": "Equities — S&P 500 point-in-time (real data)",
        "crypto": "Crypto — liquid pairs (real data)",
    },
    "real_cm": {
        "crypto": "Crypto — monthly top-40 by volume, point-in-time (Coin Metrics, real data)",
    },
}


def check_panels(data_source: str, markets: list[str] | None = None) -> None:
    """Fail early (before any file is touched) when a panel directory is incomplete."""
    raw = DATA_DIR / "raw" / data_source
    for market, cfg in MARKETS.items():
        if markets is not None and market not in markets:
            continue
        missing = [name for name in (cfg["panel"], cfg["membership"]) if not (raw / name).exists()]
        if missing:
            raise SystemExit(
                f"[campaign] missing {data_source} panel files in {raw} ({market}): {', '.join(missing)}. "
                "Synthetic: run scripts/build_demo_data.py. Real: build panels with the schema in README (Data)."
            )


def prepare_market(market: str, data_source: str = "synthetic") -> dict:
    cfg = MARKETS[market]
    ppy = int(cfg["periods_per_year"])
    check_panels(data_source, [market])
    raw = DATA_DIR / "raw" / data_source
    if data_source != "synthetic":
        title = SOURCE_TITLES.get(data_source, {}).get(market) or cfg["title"].replace(" (synthetic)", " (real data)")
        cfg = {**cfg, "title": title, "short": cfg["short"].replace("top-50", "real")}
    panel = load_price_panel(raw / cfg["panel"])
    mem = load_membership(raw / cfg["membership"])
    close_all, volume_all = panel["close"], panel["volume"]
    T = len(close_all)
    pit = PointInTimeUniverse.from_intervals(mem)
    last_date = close_all.index[-1]

    dev_folds, holdout_idx, _ = freeze_holdout(
        T,
        n_folds=4,
        embargo_frac=EMBARGO_FRAC,
        label_horizon=LABEL_HORIZON,
        holdout_months=HOLDOUT_MONTHS,
        periods_per_year=ppy,
        min_train_frac=0.5,
    )
    n_dev = T - len(holdout_idx)
    n_dev_eligible = n_dev - LABEL_HORIZON
    E0 = int(dev_folds[0].test[0])
    # Both splitters must score the same label-safe development window.
    # The final starts whose forward labels reach the frozen holdout are excluded.
    eval_idx = close_all.index[E0:n_dev_eligible]
    hold_dates = close_all.index[n_dev:]

    surv = pit.survivors_only(close_all.index)
    surv_cols = [str(t) for t in close_all.columns if surv.is_member(str(t), last_date)]
    all_cols = [str(t) for t in close_all.columns]

    universes: dict[str, dict] = {}
    for kind, cols, uni in (("pit", all_cols, pit), ("surv", surv_cols, None)):
        close_u = close_all[cols]
        volume_u = volume_all[cols]
        rets = close_u.pct_change(fill_method=None)
        sigma, adv = cost_inputs(close_u, volume_u)
        member = membership_mask(uni, close_all.index, cols)
        # Members only, on every date: standardisation, training rows, scores, ranks and benchmark.
        long_df = make_long_frame(close_u, volume_u, horizon=LABEL_HORIZON, member=member)
        bench = rets.where(member).mean(axis=1, skipna=True)  # passive equal-weight of universe members
        universes[kind] = {
            "cols": cols,
            "close": close_u,
            "volume": volume_u,
            "rets": rets,
            "sigma": sigma,
            "adv": adv,
            "long": long_df,
            "member": member,
            "bench": bench,
        }

    return {
        "market": market,
        "cfg": cfg,
        "data_source": data_source,
        "ppy": ppy,
        "T": T,
        "n_dev": n_dev,
        "n_dev_eligible": n_dev_eligible,
        "E0": E0,
        "eval_idx": eval_idx,
        "hold_dates": hold_dates,
        "dev_folds": dev_folds,
        "pit": pit,
        "surv_cols": surv_cols,
        "all_cols": all_cols,
        "universes": universes,
        "dates": close_all.index,
    }


# ---------------------------------------------------------------------------
# Weights, backtests, ladders
# ---------------------------------------------------------------------------

def _weights_for(U: dict, model: str, folds: list[Fold] | None, eval_idx: pd.DatetimeIndex, seed: int) -> pd.DataFrame:
    """Build target weights on the evaluation index (NaN row = hold)."""
    cols = U["cols"]
    member = U["member"].reindex(index=eval_idx, columns=cols)
    if model == "buy_and_hold":
        first = eval_idx[0]
        active = U["close"].loc[first].notna() & U["member"].loc[first]
        n_active = int(active.sum())
        w_first = pd.Series(np.where(active.to_numpy(), 1.0 / max(n_active, 1), 0.0), index=cols)
        w = buy_and_hold_weights(w_first, eval_idx)
    elif model == "one_over_n":
        active = U["close"].reindex(index=eval_idx, columns=cols).notna() & member
        w = equal_weight_weights(active, rebalance="ME")
    elif model == "momentum":
        scores = momentum_scores(U["close"]).reindex(index=eval_idx, columns=cols).where(member)
        w = mask_to_rebalance(scores_to_weights(scores), "W-FRI")
    else:
        if folds is None:
            raise ValueError(f"{model} needs folds")
        oof = run_ml_oof(
            model,
            U["long"],
            folds,
            seed=seed,
            tune=True,
            close=U["close"],
            volume=U["volume"],
            label_horizon=LABEL_HORIZON,
            member=U["member"],
        )
        scores = oof_to_scores_wide(oof.predictions, U["close"]).reindex(index=eval_idx, columns=cols)
        w = mask_to_rebalance(scores_to_weights(scores), "W-FRI")
    w = w.reindex(index=eval_idx, columns=cols)
    # Never trade a ticker outside its membership dates. Hold rows (all-NaN) stay NaN.
    w = w.mask((~member) & w.notna(), 0.0)
    return w.astype(float)


def _backtest(U: dict, weights: pd.DataFrame, eval_idx: pd.DatetimeIndex, cost_model: CostModel, ppy: int) -> dict:
    cols = U["cols"]
    res = run_backtest(
        weights,
        U["rets"].reindex(index=eval_idx, columns=cols),
        cost_model,
        sigma=U["sigma"].reindex(index=eval_idx, columns=cols),
        adv=U["adv"].reindex(index=eval_idx, columns=cols),
        benchmark_returns=U["bench"].reindex(eval_idx),
        periods_per_year=float(ppy),
        eval_start=eval_idx[0],
    )
    raw = U["rets"].reindex(index=eval_idx, columns=cols)
    member = U["member"].reindex(index=eval_idx, columns=cols)
    # The original benchmark mean skips missing members. A finite mean is
    # not complete equal-weight benchmark support. Preserve the legacy result
    # but withhold its unsupported chart path.
    benchmark_support = (member.notna().all(axis=1) & member.eq(True).any(axis=1)
                         & ((~member.eq(True)) | (np.isfinite(raw) & raw.ge(-1))).all(axis=1)
                         & U["bench"].reindex(eval_idx).notna())
    return {
        "metrics": res.metrics,
        "strategy_chart_support": res.missing_held_by_date.reindex(eval_idx).eq(0),
        "benchmark_chart_support": benchmark_support.astype(bool),
        "net": res.net_returns.reindex(eval_idx),
        "gross": res.gross_returns.reindex(eval_idx),
        "costs": res.costs.reindex(eval_idx),
        "turnover": res.turnover.reindex(eval_idx),
        "bench": res.benchmark_returns.reindex(eval_idx),
    }


def development_folds(prep: dict, seed: int) -> dict[str, list[Fold]]:
    """Both split families use the same label-safe development sample."""
    end = prep["n_dev_eligible"]
    holdout_start = prep["n_dev"]
    if end + LABEL_HORIZON != holdout_start:
        raise ValueError("development boundary does not reserve the label horizon")
    folds = {"pwf": prep["dev_folds"], "kfold": RandomKFoldSplitter(n_folds=4, seed=seed).split(end)}
    for family in folds.values():
        for f in family:
            if np.max(f.train) + LABEL_HORIZON >= holdout_start or np.max(f.test) + LABEL_HORIZON >= holdout_start:
                raise ValueError("development label crosses the held-out boundary")
    return folds


def run_market(prep: dict, log: TrialLog, cmodel: dict[int, CostModel]) -> dict:
    market = prep["market"]
    ppy = prep["ppy"]
    eval_idx = prep["eval_idx"]
    results: dict[tuple, dict] = {}
    t_start = time.time()

    for seed in SEEDS:
        folds_by = development_folds(prep, seed)
        for ukind in ("pit", "surv"):
            U = prep["universes"][ukind]
            for model in MODEL_NAMES:
                splits = ("pwf",) if model in BASELINES else ("pwf", "kfold")
                for split in splits:
                    t0 = time.time()
                    folds = folds_by[split] if model not in BASELINES else None
                    w = _weights_for(U, model, folds, eval_idx, seed)
                    for cost in LAB_COSTS:
                        r = _backtest(U, w, eval_idx, cmodel[cost], ppy)
                        results[(model, ukind, split, cost, seed)] = r
                        m = r["metrics"]
                        log.append(
                            {
                                "market": market,
                                "model": model,
                                "splitter": split,
                                "universe": ukind,
                                "cost_bps": int(cost),
                                "seed": int(seed),
                                "label_horizon": LABEL_HORIZON,
                                "embargo_frac": EMBARGO_FRAC,
                                "eval_start": eval_idx[0].date().isoformat(),
                                "eval_end": eval_idx[-1].date().isoformat(),
                            },
                            {
                                "sharpe": float(m["sharpe"]),
                                "sharpe_per_period": float(m["sharpe_per_period"]),
                                "gross_sharpe": float(m["gross_sharpe"]),
                                "cagr": float(m["cagr"]),
                                "max_drawdown": float(m["max_drawdown"]),
                                "cvar_95": float(m["cvar_95"]),
                                "total_cost": float(m["total_cost"]),
                            },
                            run_id=f"trial-{'eq' if market == 'equities' else 'cr'}-{model}-{split}-{ukind}-c{cost:02d}-s{seed}",
                            note="baseline (splitter has no effect)" if model in BASELINES else "",
                        )
                    if model in BASELINES:
                        # Same weights for both splitters; copy so the kfold config exists.
                        for cost in LAB_COSTS:
                            results[(model, ukind, "kfold", cost, seed)] = results[(model, ukind, "pwf", cost, seed)]
                    print(
                        f"[campaign] {market} seed={seed} universe={ukind} {model}/{split} done in {time.time() - t0:.1f}s",
                        flush=True,
                    )
        print(f"[campaign] {market} seed={seed} finished ({time.time() - t_start:.0f}s)", flush=True)
    return results


def ladder_for_market(prep: dict, results: dict) -> dict:
    """Build the 2x2x2 ladder cells and Shapley decomposition per (model, seed)."""
    out: dict[str, dict] = {}
    for model in MODEL_NAMES:
        out[model] = {}
        for seed in SEEDS:
            cells: list[LadderCell] = []
            for split_on in (False, True):
                for universe_on in (False, True):
                    for costs_on in (False, True):
                        split = "pwf" if split_on else "kfold"
                        ukind = "pit" if universe_on else "surv"
                        cost = HONEST_COST_BPS if costs_on else 0
                        r = results[(model, ukind, split, cost, seed)]
                        m = r["metrics"]
                        cell = LadderCell(
                            split_on=split_on,
                            universe_on=universe_on,
                            costs_on=costs_on,
                            sharpe=float(m["sharpe"]),
                            metrics={
                                "gross_sharpe": float(m["gross_sharpe"]),
                                "cagr": float(m["cagr"]),
                                "max_drawdown": float(m["max_drawdown"]),
                                "cvar_95": float(m["cvar_95"]),
                                "total_cost": float(m["total_cost"]),
                                "avg_turnover": float(m["avg_turnover"]),
                            },
                        )
                        cells.append(cell)
            decomp = ladder_loss_decomposition(cells)
            # Nested path shown in the wireframe: naive -> +purge -> +point-in-time -> +costs.
            path_keys = [
                frozenset(),
                frozenset({"split"}),
                frozenset({"split", "universe"}),
                frozenset({"split", "universe", "costs"}),
            ]
            by_key = {c.key: c for c in cells}
            path = []
            for k in path_keys:
                c = by_key[k]
                path.append(
                    {
                        "key": "|".join(sorted(k)) if k else "naive",
                        "label": (
                            "Naive (random K-fold, survivors, zero cost)"
                            if not k
                            else "+ purge (purged walk-forward)"
                            if k == frozenset({"split"})
                            else "+ point-in-time universe"
                            if k == frozenset({"split", "universe"})
                            else "+ costs (fee + spread + impact)"
                        ),
                        "sharpe": float(c.sharpe),
                        "split_on": c.split_on,
                        "universe_on": c.universe_on,
                        "costs_on": c.costs_on,
                    }
                )
            cell_dicts = []
            for c in cells:
                d = c.to_dict()
                d["metrics"] = c.metrics
                cell_dicts.append(d)
            out[model][str(seed)] = {
                "cells": cell_dicts,
                "decomposition": decomp,
                "path": path,
                "naive_sharpe": float(decomp["naive_sharpe"]),
                "honest_sharpe": float(decomp["honest_sharpe"]),
                "total_loss": float(decomp["total_loss"]),
            }
    return out


# ---------------------------------------------------------------------------
# Run records for the Lab
# ---------------------------------------------------------------------------

def build_run_record(
    prep: dict,
    results: dict,
    ladder: dict,
    model: str,
    split: str,
    cost: int,
    seed: int,
    commit: str | None,
) -> dict:
    market = prep["market"]
    cfg = prep["cfg"]
    ppy = prep["ppy"]
    eval_idx = prep["eval_idx"]
    r = results[(model, "pit", split, cost, seed)]
    m = r["metrics"]
    rid = make_run_id(market, model, split, cost, seed)

    # Use every expected label: sampling could hide a gap or missed peak.
    # Older recovery records without per-date support cannot prove a complete path.
    strategy_support = r.get("strategy_chart_support", pd.Series(False, index=eval_idx))
    benchmark_support = r.get("benchmark_chart_support", pd.Series(False, index=eval_idx))
    paths = {
        "gross": validated_nav_path(r["gross"], expected_index=eval_idx, support=strategy_support),
        "net": validated_nav_path(r["net"], expected_index=eval_idx, support=strategy_support),
        "benchmark": validated_nav_path(r["bench"], expected_index=eval_idx, support=benchmark_support),
    }
    dates = [pd.Timestamp(d).date().isoformat() for d in eval_idx]
    def nullable(series):
        return [float(v) if np.isfinite(v) else None for v in series]
    validated_dd = (max(0., -float(paths["net"]["drawdown"].min()))
                    if paths["net"]["status"].eq("validated").all() else None)

    cost_model = cost_models()[cost]
    lad = ladder[model][str(seed)]
    record = {
        "run_id": rid,
        "config": {
            "universe": market,
            "model": model,
            "splitter": split,
            "cost_bps": int(cost),
            "seed": int(seed),
        },
        "meta": {
            "universe_title": cfg["title"],
            "data": prep.get("data_source", "synthetic"),
            "synthetic": prep.get("data_source", "synthetic") == "synthetic",
            "data_note": (
                "Synthetic demo data. Not real market data. Not a backtest on real history."
                if prep.get("data_source", "synthetic") == "synthetic"
                else "Real market data panels (data/raw/real). Research and education only."
            ),
            "label_horizon_days": LABEL_HORIZON,
            "embargo_frac": EMBARGO_FRAC,
            "n_folds": 4,
            "periods_per_year": ppy,
            "eval_start": eval_idx[0].date().isoformat(),
            "eval_end": eval_idx[-1].date().isoformat(),
            "n_days": int(len(eval_idx)),
            "n_assets": int(len(prep["universes"]["pit"]["cols"])),
            "cost_model": cost_model.to_dict(),
            "cost_label": "zero (frictionless)" if cost == 0 else f"{cost} bps linear + square-root impact",
            "holdout_sealed": prep["hold_dates"][0].date().isoformat() + " to " + prep["hold_dates"][-1].date().isoformat(),
            "git_commit": commit,
            "disclaimer": DISCLAIMER,
        },
        "metrics": {
            "net_sharpe": float(m["sharpe"]),
            "gross_sharpe": float(m["gross_sharpe"]),
            "cagr": float(m["cagr"]),
            "annual_volatility": float(m["annual_volatility"]),
            "max_drawdown": float(m["max_drawdown"]),
            "var_95": float(m["var_95"]),
            "cvar_95": float(m["cvar_95"]),
            "avg_turnover": float(m["avg_turnover"]),
            "total_cost": float(m["total_cost"]),
            "benchmark_sharpe": float(m["benchmark_sharpe"]),
            "hit_rate": float(m["hit_rate"]),
            "total_return": float(m["total_return"]),
            "sharpe_per_period": float(m["sharpe_per_period"]),
            "n_obs": int(m["n_obs"]),
        },
        "equity": {"dates": dates, **{k: nullable(p["nav"]) for k, p in paths.items()}},
        "drawdown": {"dates": dates, "net": nullable(paths["net"]["drawdown"])},
        "chart_path": {"schema": CHART_SCHEMA,
                       "status": {k: p["status"].tolist() for k, p in paths.items()},
                       "validated_net_max_drawdown": validated_dd},
        "ladder": {
            "cells": lad["cells"],
            "decomposition": lad["decomposition"],
            "path": lad["path"],
            "highlight_key": "costs|split|universe" if (split == "pwf" and cost == HONEST_COST_BPS) else _key_for(split, cost),
        },
    }
    validate_gap_aware_chart(record)
    return record


def _key_for(split: str, cost: int) -> str:
    parts = []
    if split == "pwf":
        parts.append("split")
    if cost > 0:
        parts.append("costs")
    return "|".join(sorted(parts))


# ---------------------------------------------------------------------------
# Hypotheses, SPA, DSR, holdout
# ---------------------------------------------------------------------------

def save_trial_returns(prep_all: dict[str, dict], results_all: dict[str, dict]) -> None:
    """Daily gross/net returns and turnover of every trial (local, git-ignored): input of run_diagnostics.py."""
    for market, results in results_all.items():
        for field in ("net", "gross", "turnover"):
            frame = pd.DataFrame(
                {f"{m}|{u}|{sp}|{c}|{s}": r[field] for (m, u, sp, c, s), r in results.items()},
                index=prep_all[market]["eval_idx"],
            )
            frame.astype("float32").to_parquet(ARTIFACTS_DIR / f"trial_{field}_{market}.parquet")


def evaluate_hypotheses(
    prep_all: dict[str, dict], results_all: dict[str, dict], log: TrialLog, prior_trials: int = 0
) -> dict:
    trial_srs = log.trial_srs()
    n_trials = log.count() + int(prior_trials)
    synthetic = all(p.get("data_source", "synthetic") == "synthetic" for p in prep_all.values())
    out: dict = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "trial_count": int(n_trials),
        "prior_trials_counted": int(prior_trials),
        "data": "synthetic" if synthetic else "real",
        "data_note": (
            "All tests below use SYNTHETIC demo data."
            if synthetic
            else f"Tests use real-data panels (data/raw/{sorted({p.get('data_source') for p in prep_all.values()})[0]})."
        ),
        "H1": {},
        "H2": {},
        "spa": {},
        "verdict_gate": {},
    }
    for market, prep in prep_all.items():
        ppy = prep["ppy"]
        res = results_all[market]

        # --- SPA: honest-cell long-short strategies vs the honest 1/N portfolio ---
        bench = res[("one_over_n", "pit", "pwf", HONEST_COST_BPS, SEEDS[0])]["net"]
        strat_cols = {m: res[(m, "pit", "pwf", HONEST_COST_BPS, SEEDS[0])]["net"] for m in STRATEGY_MODELS}
        matrix = pd.DataFrame(strat_cols)
        spa = spa_test(matrix, bench, n_boot=2000, seed=42)
        spa_seed_mean: dict = {}
        try:
            mean_cols = {
                m: pd.concat([res[(m, "pit", "pwf", HONEST_COST_BPS, s)]["net"] for s in SEEDS], axis=1).mean(axis=1)
                for m in STRATEGY_MODELS
            }
            mean_bench = pd.concat(
                [res[("one_over_n", "pit", "pwf", HONEST_COST_BPS, s)]["net"] for s in SEEDS], axis=1
            ).mean(axis=1)
            sp2 = spa_test(pd.DataFrame(mean_cols), mean_bench, n_boot=2000, seed=42)
            spa_seed_mean = {
                "p_lower": sp2.p_lower,
                "p_consistent": sp2.p_consistent,
                "p_upper": sp2.p_upper,
                "statistic": sp2.statistic,
                "best": sp2.best,
            }
        except Exception as exc:  # noqa: BLE001
            spa_seed_mean = {"error": str(exc)[:200]}
        spa_dict = {
            "benchmark": "1/N honest net (monthly rebalance, purged walk-forward universe, honest costs)",
            "strategies": list(STRATEGY_MODELS),
            "p_lower": spa.p_lower,
            "p_consistent": spa.p_consistent,
            "p_upper": spa.p_upper,
            "statistic": spa.statistic,
            "best": spa.best,
            "t_stats": spa.t_stats,
            "means_excess": spa.means,
            "n_boot": spa.n_boot,
            "block_len": spa.block_len,
            "seed_mean_returns": spa_seed_mean,
            "pass": bool(spa.p_consistent < 0.05 and max(spa.means.values()) > 0.0),
            "rule": "SPA passes if Hansen's consistent p-value < 0.05 and the best strategy has positive mean excess return",
        }
        out["spa"][market] = spa_dict

        # --- H1: net Sharpe gap LightGBM - ridge (honest cell) ---
        h1_markets: dict = {}
        for seed in SEEDS:
            a = res[("lightgbm", "pit", "pwf", HONEST_COST_BPS, seed)]["net"]
            b = res[("ridge", "pit", "pwf", HONEST_COST_BPS, seed)]["net"]
            gap = paired_block_bootstrap_gap(a, b, n_boot=2000, periods_per_year=ppy, seed=42)
            gap["lightgbm_net_sharpe"] = float(res[("lightgbm", "pit", "pwf", HONEST_COST_BPS, seed)]["metrics"]["sharpe"])
            gap["ridge_net_sharpe"] = float(res[("ridge", "pit", "pwf", HONEST_COST_BPS, seed)]["metrics"]["sharpe"])
            gap["lightgbm_gross_sharpe"] = float(res[("lightgbm", "pit", "pwf", 0, seed)]["metrics"]["sharpe"])
            gap["ridge_gross_sharpe"] = float(res[("ridge", "pit", "pwf", 0, seed)]["metrics"]["sharpe"])
            gap["rejected"] = bool(
                np.isfinite(gap["ci_low"]) and np.isfinite(gap["ci_high"]) and (gap["ci_low"] > 0 or gap["ci_high"] < 0)
            )
            gap["direction"] = "lightgbm_higher" if gap["gap"] > 0 else "lightgbm_lower"
            h1_markets[str(seed)] = gap
        primary = h1_markets[str(SEEDS[0])]
        out["H1"][market] = {
            "seed": SEEDS[0],
            "gap": primary["gap"],
            "ci_low": primary["ci_low"],
            "ci_high": primary["ci_high"],
            "p_value": primary["p_value"],
            "lightgbm_net_sharpe": primary["lightgbm_net_sharpe"],
            "ridge_net_sharpe": primary["ridge_net_sharpe"],
            "lightgbm_gross_sharpe": primary["lightgbm_gross_sharpe"],
            "ridge_gross_sharpe": primary["ridge_gross_sharpe"],
            "rejected": primary["rejected"],
            "direction": primary["direction"],
            "per_seed": h1_markets,
            "rule": "H1 rejected if the 95% paired block-bootstrap CI of net Sharpe(LightGBM) - net Sharpe(ridge) excludes 0",
            "spa_pass": spa_dict["pass"],
        }
        out["H1"]["rule"] = "H1 (LightGBM edge over ridge shrinks to insignificance after costs) is rejected if the net gap CI excludes 0"

        # --- H2: random K-fold minus purged walk-forward, same model/data/window ---
        h2_market: dict = {}
        for model in ML_MODELS:
            diffs = []
            per_seed = {}
            for seed in SEEDS:
                kf = res[(model, "pit", "kfold", HONEST_COST_BPS, seed)]["metrics"]
                pw = res[(model, "pit", "pwf", HONEST_COST_BPS, seed)]["metrics"]
                gk = res[(model, "pit", "kfold", 0, seed)]["metrics"]["sharpe"]
                gp = res[(model, "pit", "pwf", 0, seed)]["metrics"]["sharpe"]
                diff = float(kf["sharpe"] - pw["sharpe"])
                diffs.append(diff)
                per_seed[str(seed)] = {
                    "kfold_net_sharpe": float(kf["sharpe"]),
                    "pwf_net_sharpe": float(pw["sharpe"]),
                    "inflation": diff,
                    "kfold_gross_sharpe": float(gk),
                    "pwf_gross_sharpe": float(gp),
                    "gross_inflation": float(gk - gp),
                }
            ci = mean_ci(diffs)
            inflation = bool(np.isfinite(ci["ci_low"]) and ci["mean"] > 0 and ci["ci_low"] > 0)
            # Pre-registered table: H2 (random K-fold overstates) is *rejected if there is no inflation
            # across seeds*. Significant inflation therefore supports H2 (not rejected).
            h2_market[model] = {
                "mean_inflation": ci["mean"],
                "ci_low": ci["ci_low"],
                "ci_high": ci["ci_high"],
                "n_seeds": ci["n"],
                "inflation_significant": inflation,
                "rejected": not inflation,
                "per_seed": per_seed,
            }
        out["H2"][market] = h2_market
        out["H2"][market]["summary"] = {
            "main_model_lightgbm_inflation": h2_market["lightgbm"]["mean_inflation"],
            "main_model_lightgbm_ci": [h2_market["lightgbm"]["ci_low"], h2_market["lightgbm"]["ci_high"]],
        }

        # --- Verdict gate: the fully honest cell of the best honest model must pass DSR and SPA ---
        mean_honest = {}
        for model in MODEL_NAMES:
            vals = [res[(model, "pit", "pwf", HONEST_COST_BPS, s)]["metrics"]["sharpe"] for s in SEEDS]
            mean_honest[model] = float(np.mean(vals))
        best_model = max(mean_honest, key=mean_honest.get)
        best_ret = res[(best_model, "pit", "pwf", HONEST_COST_BPS, SEEDS[0])]["net"]
        dsr_best = deflated_sharpe_ratio(
            best_ret.to_numpy(dtype=float), n_trials=n_trials, trial_srs=trial_srs, periods_per_year=float(ppy)
        )
        spa_pass = bool(spa_dict["pass"] and best_model in STRATEGY_MODELS and spa_dict["means_excess"].get(best_model, 0.0) > 0)
        gate = verdict_gate(bool(dsr_best.dsr >= 0.95), spa_pass, mean_honest[best_model])
        out["verdict_gate"][market] = {
            "best_honest_model": best_model,
            "honest_net_sharpe_mean": mean_honest[best_model],
            "honest_net_sharpe_by_model_mean": mean_honest,
            "dsr": dsr_best.to_dict(),
            "dsr_pass": bool(dsr_best.dsr >= 0.95),
            "spa_pass": spa_pass,
            "spa_p_consistent": spa.p_consistent,
            "n_trials": int(n_trials),
            "gate": gate,
        }
    # Overall verdict gate: passes only if both markets pass
    out["verdict_gate"]["overall"] = {
        "passed": bool(all(out["verdict_gate"][m]["gate"]["passed"] for m in prep_all)),
        "by_market": {m: bool(out["verdict_gate"][m]["gate"]["passed"]) for m in prep_all},
    }
    out["H1"]["rejected_any_market"] = bool(
        any(out["H1"][m]["rejected"] for m in prep_all)
    )
    out["H2"]["rejected_any_market_lightgbm"] = bool(
        any(out["H2"][m]["lightgbm"]["rejected"] for m in prep_all)
    )
    out["H2"]["inflation_all_markets_lightgbm"] = bool(
        all(out["H2"][m]["lightgbm"]["inflation_significant"] for m in prep_all)
    )
    out["H2"]["rule"] = (
        "Inflation = net Sharpe(random K-fold) - net Sharpe(purged walk-forward), same model, data and evaluation window. "
        "Significant inflation = mean > 0 and 95% t-CI lower bound > 0. Per the pre-registered table, H2 (random "
        "K-fold overstates performance) is rejected if there is no significant inflation across seeds."
    )
    return out


def run_holdout(prep: dict, cmodel: dict[int, CostModel], commit: str | None) -> dict:
    """Open the frozen holdout once: train on dev (purged), evaluate on the holdout window."""
    market = prep["market"]
    ppy = prep["ppy"]
    T = prep["T"]
    n_dev = prep["n_dev"]
    hold_idx = np.arange(n_dev, T)
    train_end = max(1, n_dev - LABEL_HORIZON)
    fold = Fold(
        index=99,
        train=np.arange(0, train_end),
        test=hold_idx,
        purged=np.arange(train_end, n_dev),
        embargoed=np.array([], dtype=int),
    )
    U = prep["universes"]["pit"]
    if U.get("long") is None:
        U["long"] = make_long_frame(U["close"], U["volume"], horizon=LABEL_HORIZON, member=U["member"])
    hold_dates = prep["hold_dates"]
    out: dict = {"market": market, "models": {}}
    series: dict[str, pd.Series] = {}
    support: dict[str, pd.Series] = {}
    for model in MODEL_NAMES:
        folds = None if model in BASELINES else [fold]
        w = _weights_for(U, model, folds, hold_dates, SEEDS[0])
        r = _backtest(U, w, hold_dates, cmodel[HONEST_COST_BPS], ppy)
        m = r["metrics"]
        series[model] = r["net"]
        support[model] = r["strategy_chart_support"]
        out["models"][model] = {
            "net_sharpe": float(m["sharpe"]),
            "gross_sharpe": float(m["gross_sharpe"]),
            "cagr": float(m["cagr"]),
            "max_drawdown": float(m["max_drawdown"]),
            "cvar_95": float(m["cvar_95"]),
            "total_cost": float(m["total_cost"]),
            "benchmark_sharpe": float(m["benchmark_sharpe"]),
        }
    best_model = max(out["models"], key=lambda k: out["models"][k]["net_sharpe"])
    out["best_model"] = best_model
    nav = validated_nav_path(series[best_model], expected_index=hold_dates, support=support[best_model])
    dates = [d.date().isoformat() for d in hold_dates]
    net = [float(v) if np.isfinite(v) else None for v in nav["nav"]]
    out.update(
        {
            "start": hold_dates[0].date().isoformat(),
            "end": hold_dates[-1].date().isoformat(),
            "n_days": int(len(hold_dates)),
            "n_assets": int(len(U["cols"])),
            "cost_bps": HONEST_COST_BPS,
            "seed": SEEDS[0],
            "label_horizon_days": LABEL_HORIZON,
            "opened_once": True,
            "data_note": (
                "SYNTHETIC demo data. The 18-month holdout is sealed during model development and opened once here."
                if prep.get("data_source", "synthetic") == "synthetic"
                else "Real-data panels. The 18-month holdout is sealed during model development and opened once here."
            ),
            "equity": {"dates": dates, "net": net, "model": best_model,
                       "schema": CHART_SCHEMA, "status": nav["status"].tolist()},
            "git_commit": commit,
        }
    )
    return out


def open_holdouts(prep_all: dict[str, dict], cmodel: dict[int, CostModel], commit: str | None, opener=None) -> dict:
    """Open each market's frozen holdout once, each with its own prepared market.

    (An earlier version reused the loop variable of a previous loop, so every market's holdout
    was computed on the last market's data; tests/test_campaign.py guards against that.)
    """
    opener = opener or run_holdout
    out: dict[str, dict] = {}
    for market, prep in prep_all.items():
        print(f"[campaign] opening holdout once for {market} ...", flush=True)
        out[market] = opener(prep, cmodel, commit)
        for u in prep.get("universes", {}).values():
            u["long"] = None
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the QuantAI research campaign.")
    ap.add_argument(
        "--data",
        default="synthetic",
        help="panel source directory under data/raw/ (default: synthetic; real = data/raw/real; "
        "real_cm = Coin Metrics crypto panel from scripts/build_coinmetrics_panels.py). Same schema in all.",
    )
    ap.add_argument(
        "--markets",
        default=",".join(MARKETS),
        help="comma-separated markets to run (default: equities,crypto). Set QUANTAI_ARTIFACTS_DIR to keep a "
        "real-data campaign apart from the synthetic demo artifacts.",
    )
    ap.add_argument("--prior-trials", type=int, default=0,
                    help="trials already spent on this data in earlier campaigns; added to N in the deflated Sharpe ratio")
    ap.add_argument("--holdout-reopened", default="", metavar="REASON",
                    help="state why the holdout is evaluated again (recorded in holdout.json; it is then no longer 'opened once')")
    args = ap.parse_args()
    data_source = args.data
    if not data_source.replace("_", "").isalnum():
        raise SystemExit("--data must be a plain directory name under data/raw/")
    markets = [m.strip() for m in args.markets.split(",") if m.strip()]
    unknown = [m for m in markets if m not in MARKETS]
    if unknown or not markets:
        raise SystemExit(f"--markets: unknown {unknown}; choose from {list(MARKETS)}")
    check_panels(data_source, markets)
    t0 = time.time()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    commit = git_commit()

    # Archive any previous trial log (never edited or deleted; a campaign starts a new chain).
    if TRIALS_PATH.exists() and TRIALS_PATH.stat().st_size > 0:
        archive = ARTIFACTS_DIR / "archive"
        archive.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        shutil.move(str(TRIALS_PATH), str(archive / f"trials_{stamp}.jsonl"))
    log = TrialLog(TRIALS_PATH)

    cmodel = cost_models()
    prep_all: dict[str, dict] = {}
    results_all: dict[str, dict] = {}
    for market in markets:
        print(f"[campaign] preparing {market} ...", flush=True)
        prep = prepare_market(market, data_source=data_source)
        prep_all[market] = prep
        print(
            f"[campaign] {market}: T={prep['T']} dev_eval={prep['eval_idx'][0].date()}..{prep['eval_idx'][-1].date()} "
            f"({len(prep['eval_idx'])} days), holdout={prep['hold_dates'][0].date()}..{prep['hold_dates'][-1].date()} "
            f"({len(prep['hold_dates'])} days), pit_assets={len(prep['all_cols'])}, survivors={len(prep['surv_cols'])}",
            flush=True,
        )
        results_all[market] = run_market(prep, log, cmodel)
        # Free the long frames of this market once its runs are done to keep memory low.
        for u in prep["universes"].values():
            u["long"] = None

    ok, msg = log.verify()
    print(f"[campaign] trial log verify: {ok} {msg} (records={log.count()})", flush=True)
    if not ok:
        raise SystemExit("trial log verification failed")

    save_trial_returns(prep_all, results_all)
    hypotheses = evaluate_hypotheses(prep_all, results_all, log, args.prior_trials)
    trial_srs = log.trial_srs()
    n_trials = log.count() + args.prior_trials

    ladders_all: dict[str, dict] = {}
    for market, prep in prep_all.items():
        ladders_all[market] = ladder_for_market(prep, results_all[market])

    # DSR + ladder verdict info per market for the run records.
    for market in prep_all:
        gate = hypotheses["verdict_gate"][market]
        spa = hypotheses["spa"][market]
        for model in MODEL_NAMES:
            for seed in SEEDS:
                ladder = ladders_all[market][model][str(seed)]
                ladder["verdict_gate"] = gate["gate"]
                ladder["spa"] = {
                    "p_consistent": spa["p_consistent"],
                    "p_lower": spa["p_lower"],
                    "p_upper": spa["p_upper"],
                    "pass": spa["pass"],
                    "best": spa["best"],
                }

    # Write the 288 Backtest Lab runs.
    n_runs = 0
    for market, prep in prep_all.items():
        ppy = float(prep["ppy"])
        for model in MODEL_NAMES:
            for split in ("pwf", "kfold"):
                for cost in LAB_COSTS:
                    for seed in SEEDS:
                        rec = build_run_record(prep, results_all[market], ladders_all[market], model, split, cost, seed, commit)
                        net = results_all[market][(model, "pit", split, cost, seed)]["net"]
                        dsr = deflated_sharpe_ratio(
                            net.to_numpy(dtype=float), n_trials=n_trials, trial_srs=trial_srs, periods_per_year=ppy
                        )
                        rec["dsr"] = dsr.to_dict()
                        rec["dsr"]["pass"] = bool(dsr.dsr >= 0.95)
                        rec["ladder"]["verdict_gate"] = hypotheses["verdict_gate"][market]["gate"]
                        rec["ladder"]["spa"] = ladders_all[market][model][str(seed)]["spa"]
                        write_json(RUNS_DIR / f"{rec['run_id']}.json", rec)
                        n_runs += 1

    # Holdout (opened once, after everything else is fixed).
    holdout_all = open_holdouts(prep_all, cmodel, commit)
    if args.holdout_reopened:
        for h in holdout_all.values():
            h["opened_once"] = False
            h["reopened_reason"] = args.holdout_reopened
            h["data_note"] = (
                "Synthetic demo panels. This holdout was evaluated before; see reopened_reason."
                if data_source == "synthetic"
                else "Real-data panels. This holdout was evaluated before; see reopened_reason."
            )

    write_json(ARTIFACTS_DIR / "ladder.json", {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "markets": ladders_all})
    write_json(ARTIFACTS_DIR / "hypotheses.json", hypotheses)
    write_json(ARTIFACTS_DIR / "holdout.json", {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "markets": holdout_all})

    summary = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": commit,
        "data": data_source,
        "data_note": (
            "All campaign results use SYNTHETIC demo data. Not real market data."
            if data_source == "synthetic"
            else f"All campaign results use real-data panels in data/raw/{data_source}."
        ),
        "disclaimer": DISCLAIMER,
        "protocol": {
            "seeds": SEEDS,
            "label_horizon_days": LABEL_HORIZON,
            "embargo_frac": EMBARGO_FRAC,
            "n_folds": 4,
            "min_train_frac": 0.5,
            "holdout_months": HOLDOUT_MONTHS,
            "campaign_version": "label-safe-development-v2",
            "development_tail_excluded": LABEL_HORIZON,
            "lab_cost_bps": LAB_COSTS,
            "honest_cost_bps": HONEST_COST_BPS,
            "honest_cost_model": cmodel[HONEST_COST_BPS].to_dict(),
            "models": list(MODEL_NAMES),
            "trials_logged": int(log.count()),
            "prior_trials_counted": int(args.prior_trials),
            "trial_log_verified": True,
        },
        "markets": {
            market: {
                "title": prep["cfg"]["title"],
                "short": prep["cfg"]["short"],
                "periods_per_year": prep["ppy"],
                "n_assets": len(prep["all_cols"]),
                "n_survivors_only": len(prep["surv_cols"]),
                "eval_start": prep["eval_idx"][0].date().isoformat(),
                "eval_end": prep["eval_idx"][-1].date().isoformat(),
                "eval_days": int(len(prep["eval_idx"])),
                "development_label_safe_days": prep["n_dev_eligible"],
                "excluded_boundary_starts": LABEL_HORIZON,
                "holdout_start": prep["hold_dates"][0].date().isoformat(),
                "holdout_end": prep["hold_dates"][-1].date().isoformat(),
                "holdout_days": int(len(prep["hold_dates"])),
                "n_runs": len(MODEL_NAMES) * 2 * len(LAB_COSTS) * len(SEEDS),
            }
            for market, prep in prep_all.items()
        },
        "runs": n_runs,
        "hypotheses_file": "hypotheses.json",
        "ladder_file": "ladder.json",
        "holdout_file": "holdout.json",
    }
    write_json(ARTIFACTS_DIR / "campaign_summary.json", summary)
    print(f"[campaign] done: {n_runs} lab runs, {n_trials} trials, {time.time() - t0:.0f}s", flush=True)
    for market in prep_all:
        g = hypotheses["verdict_gate"][market]
        print(
            f"[campaign] {market}: best honest model={g['best_honest_model']} mean net SR={g['honest_net_sharpe_mean']:.2f} "
            f"DSR={g['dsr']['dsr']:.3f} (pass={g['dsr_pass']}) SPA p={g['spa_p_consistent']:.3f} (pass={g['spa_pass']}) "
            f"gate={g['gate']['passed']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
