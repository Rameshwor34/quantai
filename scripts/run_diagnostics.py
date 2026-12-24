"""Exploratory diagnostics on a finished campaign: overfitting probability, factor alpha, break-even cost.

These are NOT pre-registered. They describe the campaign's results and never change a verdict.

1. PBO (CSCV): if you pick the best in-sample configuration, how often is it below the median out of sample?
   Reported for all configurations of the campaign and for the naive half (random K-fold) alone.
2. Factor attribution (equities): honest net returns regressed on Fama-French five factors + momentum,
   Newey-West errors. The intercept is the alpha that is not cheap, known exposure.
3. Break-even cost: linear cost per unit of turnover at which the honest strategy earns zero.

4. Seed spread: naive and honest net Sharpe for each seed, because the ladder shows seed 42 only.
5. Holdout cost check (--holdout-cost-check <data>): the net Sharpe with and without the single costliest day. It replays
   the stored holdout (same models, seed and costs), must reproduce it exactly, and selects nothing.

Reads trial_{net,gross,turnover}_<market>.parquet written by run_campaign.py. Writes diagnostics.json.

Usage:  QUANTAI_ARTIFACTS_DIR=artifacts/real_eq python scripts/run_diagnostics.py
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.backtest.attribution import break_even_cost_bps, factor_regression, load_six_factors  # noqa: E402
from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.validate.pbo import probability_of_backtest_overfitting  # noqa: E402

LONG_ONLY = {"buy_and_hold", "one_over_n"}
HONEST_COST = "5"
SEED = "42"


def seed_sharpes(net: pd.DataFrame, ppy: float) -> dict:
    """Net Sharpe per seed in the naive cell (random split, survivors, no costs) and the honest cell."""
    out: dict = {}
    for col in net.columns:
        model, uni, split, cost, seed = col.split("|")
        cell = {("surv", "kfold", "0"): "naive", ("pit", "pwf", HONEST_COST): "honest"}.get((uni, split, cost))
        if cell:
            out.setdefault(model, {}).setdefault(cell, {})[seed] = float(net[col].mean() / net[col].std(ddof=1) * math.sqrt(ppy))
    return out


def holdout_cost_check(market: str, data: str) -> dict:
    """Replay the stored holdout and report how much of each result comes from the costliest day."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_campaign as rc

    stored = json.loads((ARTIFACTS_DIR / "holdout.json").read_text(encoding="utf-8"))["markets"][market]["models"]
    seen: list[dict] = []
    original = rc._backtest

    def record(*args):
        seen.append(original(*args))
        return seen[-1]

    rc._backtest = record
    try:
        prep = rc.prepare_market(market, data)
        rc.run_holdout(prep, rc.cost_models(), None)
    finally:
        rc._backtest = original
    out: dict = {}
    for model, res in zip(rc.MODEL_NAMES, seen, strict=True):
        net, cost = res["net"], res["gross"] - res["net"]
        sharpe = float(res["metrics"]["sharpe"])
        if abs(sharpe - stored[model]["net_sharpe"]) > 1e-6:
            raise RuntimeError(f"{market}/{model}: replay {sharpe} does not match the stored holdout {stored[model]['net_sharpe']}")
        day = cost.idxmax()
        rest = net.drop(day)
        out[model] = {
            "day": day.date().isoformat(), "cost": float(cost[day]), "net_sharpe": sharpe,
            "net_sharpe_without_day": float(rest.mean() / rest.std(ddof=1) * math.sqrt(prep["ppy"])),
            "cagr_without_day": float((1.0 + rest).prod() ** (prep["ppy"] / len(rest)) - 1.0),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Exploratory diagnostics on a finished campaign.")
    ap.add_argument("--holdout-cost-check", metavar="DATA", help="replay the stored holdout; DATA is the campaign's --data value")
    args = ap.parse_args()
    summary = json.loads((ARTIFACTS_DIR / "campaign_summary.json").read_text(encoding="utf-8"))
    out: dict = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "pre_registered": False, "markets": {}}
    for market, info in summary["markets"].items():
        net, gross, turn = (
            pd.read_parquet(ARTIFACTS_DIR / f"trial_{k}_{market}.parquet").astype(float) for k in ("net", "gross", "turnover")
        )
        ppy = float(info["periods_per_year"])
        key = pd.DataFrame([c.split("|") for c in net.columns], columns=["model", "uni", "split", "cost", "seed"], index=net.columns)
        res: dict = {"pbo": {}, "break_even_bps": {}, "factors": {}, "seed_sharpes": seed_sharpes(net, ppy)}
        if args.holdout_cost_check:
            res["holdout_costliest_day"] = holdout_cost_check(market, args.holdout_cost_check)
        families = {
            "all_configurations": key.index,
            "random_kfold_only": key.index[key["split"] == "kfold"],
            "honest_cell_only": key.index[(key["split"] == "pwf") & (key["uni"] == "pit") & (key["cost"] == HONEST_COST)],
        }
        for name, cols in families.items():
            r = probability_of_backtest_overfitting(net[cols], n_blocks=16).to_dict()
            r["mean_is_sharpe"] *= math.sqrt(ppy)  # annualised
            r["mean_oos_sharpe"] *= math.sqrt(ppy)
            res["pbo"][name] = r
        factors = load_six_factors(DATA_DIR / "open") if market == "equities" else None
        for model in key["model"].unique():
            col = f"{model}|pit|pwf|{HONEST_COST}|{SEED}"
            res["break_even_bps"][model] = {
                "bps": break_even_cost_bps(gross[col], turn[col]),
                "annual_turnover": float(turn[col].mean() * ppy),
            }
            if factors is not None:
                res["factors"][model] = factor_regression(net[col], factors, self_financing=model not in LONG_ONLY)
        if factors is not None:
            res["factor_source"] = "Kenneth R. French Data Library: 5 factors (2x3) and momentum, daily"
        out["markets"][market] = res
        p = res["pbo"]
        print(f"[diag] {market}: PBO " + ", ".join(f"{k}={v['pbo']:.2f} (n={v['n_configs']})" for k, v in p.items()), flush=True)
        for m, v in res["factors"].items():
            print(f"[diag]   {m}: alpha {v['alpha_annual']:+.1%}/yr t={v['alpha_t']:.2f} beta {v['betas']['Mkt-RF']:+.2f} R2 {v['r2']:.2f}")
        print("[diag]   break-even bps: " + ", ".join(f"{m} {v['bps'] and round(v['bps'], 1)}" for m, v in res["break_even_bps"].items()))
    (ARTIFACTS_DIR / "diagnostics.json").write_text(json.dumps(out, indent=1, allow_nan=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
