#!/usr/bin/env python
"""Regime-dependence check: yearly breakdown and high/low volatility regimes of the honest cell.

Usage:  python scripts/run_regimes.py [--runs-dir DIR] [--window 13]

Reads the public run records written by run_campaign.py + export_web_data.py
(artifacts/public/web/runs, or the tracked mirror apps/web/public/data/runs) and, for every
market x model, takes the *honest* Backtest Lab cell (purged walk-forward, 5 bps + impact,
point-in-time universe) across seeds 42-44. Writes artifacts/regimes.json.

Basis: the run records store equity curves sampled every 5 bars (rounded to 6 decimals), so the
breakdown uses non-overlapping 5-bar returns annualised with periods_per_year / 5. Volatility
regimes come from the benchmark (equal-weight point-in-time universe) using only past bars.
Synthetic demo data unless the campaign was run with --data real: the output says which.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DISCLAIMER, PUBLIC_DIR  # noqa: E402
from quantai.validate.regime import HIGH, LOW, regime_report  # noqa: E402

MARKETS = {"equities": "eq", "crypto": "cr"}
MODELS = ["buy_and_hold", "one_over_n", "momentum", "ridge", "lightgbm", "lstm"]
SEEDS = [42, 43, 44]
HONEST_SPLITTER = "pwf"
HONEST_COST_BPS = 5
SAMPLE_STEP = 5


def default_runs_dir() -> Path:
    fresh = PUBLIC_DIR / "web" / "runs"
    return fresh if fresh.exists() else ROOT / "apps" / "web" / "public" / "data" / "runs"


def load_run(runs_dir: Path, prefix: str, model: str, seed: int) -> dict | None:
    path = runs_dir / f"{prefix}-{model}-{HONEST_SPLITTER}-c{HONEST_COST_BPS:02d}-s{seed}.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def curve_returns(dates: list[str], curve: list[float]) -> pd.Series:
    s = pd.Series(np.asarray(curve, dtype=float), index=pd.to_datetime(dates))
    return s.pct_change().iloc[1:]


def _mean(values: list[float]) -> float | None:
    arr = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    return float(arr.mean()) if len(arr) else None


def summarise(per_seed: dict[int, dict]) -> dict:
    """Average the per-seed reports; keep every seed's numbers next to the mean."""
    years = sorted({y["year"] for rep in per_seed.values() for y in rep["years"]})
    by_year = []
    for yr in years:
        rows = [y for rep in per_seed.values() for y in rep["years"] if y["year"] == yr]
        by_year.append({
            "year": yr,
            "partial": any(r["partial"] for r in rows),
            "n_obs": rows[0]["n_obs"],
            "sharpe_mean": _mean([r["sharpe"] for r in rows]),
            "sharpe_by_seed": [r["sharpe"] for r in rows],
            "total_return_mean": _mean([r["total_return"] for r in rows]),
        })
    vol = {}
    for name in (HIGH, LOW):
        vol[name] = {
            "sharpe_mean": _mean([rep["volatility"][name]["sharpe"] for rep in per_seed.values()]),
            "sharpe_by_seed": [rep["volatility"][name]["sharpe"] for rep in per_seed.values()],
            "n_obs": next(iter(per_seed.values()))["volatility"][name]["n_obs"],
        }
    gaps = [rep["volatility"]["sharpe_gap_high_minus_low"] for rep in per_seed.values()]
    return {
        "seeds": sorted(per_seed),
        "overall_sharpe_mean": _mean([rep["overall"]["sharpe"] for rep in per_seed.values()]),
        "years": by_year,
        "share_years_positive_mean": _mean([rep["share_years_positive"] for rep in per_seed.values()]),
        "volatility": vol,
        "sharpe_gap_high_minus_low_mean": _mean(gaps),
        "sharpe_gap_same_sign_all_seeds": bool(len(gaps) > 0 and (all(g > 0 for g in gaps) or all(g < 0 for g in gaps))),
        "share_high": next(iter(per_seed.values()))["volatility"]["share_high"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", type=Path, default=None)
    ap.add_argument("--window", type=int, default=13, help="trailing window in sampled (5-bar) periods")
    ap.add_argument("--out", type=Path, default=ARTIFACTS_DIR / "regimes.json")
    args = ap.parse_args()
    runs_dir = args.runs_dir or default_runs_dir()
    if not runs_dir.exists():
        sys.exit(f"[regimes] no run records at {runs_dir}; run run_campaign.py and export_web_data.py first")

    out: dict = {
        "basis": f"non-overlapping {SAMPLE_STEP}-bar returns from stored equity curves (6-decimal rounding)",
        "cell": {"splitter": HONEST_SPLITTER, "cost_bps": HONEST_COST_BPS, "universe": "point-in-time"},
        "regime_rule": "high if trailing vol (ending t-1) > expanding median of past trailing vol; benchmark returns",
        "window_periods": args.window,
        "runs_dir": str(runs_dir.relative_to(ROOT)) if runs_dir.is_relative_to(ROOT) else str(runs_dir),
        "disclaimer": DISCLAIMER,
        "markets": {},
    }
    data_note = None
    for market, prefix in MARKETS.items():
        mres: dict = {"models": {}}
        bench_done = False
        for model in MODELS:
            per_seed: dict[int, dict] = {}
            for seed in SEEDS:
                rec = load_run(runs_dir, prefix, model, seed)
                if rec is None:
                    continue
                data_note = data_note or rec.get("meta", {}).get("data_note")
                mres["data"] = rec.get("meta", {}).get("data")
                eq = rec["equity"]
                ppy = float(rec.get("meta", {}).get("periods_per_year", 252)) / SAMPLE_STEP
                net = curve_returns(eq["dates"], eq["net"])
                bench = curve_returns(eq["dates"], eq["benchmark"])
                per_seed[seed] = regime_report(net, bench, ppy, window=args.window)
                if not bench_done:
                    mres["benchmark"] = regime_report(bench, bench, ppy, window=args.window)
                    mres["periods_per_year_sampled"] = ppy
                    mres["eval_start"] = eq["dates"][0]
                    mres["eval_end"] = eq["dates"][-1]
                    bench_done = True
            if per_seed:
                mres["models"][model] = summarise(per_seed)
        if mres["models"]:
            out["markets"][market] = mres
            for model, res in mres["models"].items():
                yrs = " ".join(f"{y['year']}:{y['sharpe_mean']:+.2f}" for y in res["years"])
                print(f"[regimes] {market:8s} {model:12s} overall {res['overall_sharpe_mean']:+.2f} | "
                      f"high {res['volatility'][HIGH]['sharpe_mean']:+.2f} low {res['volatility'][LOW]['sharpe_mean']:+.2f} | {yrs}",
                      flush=True)
    if not out["markets"]:
        sys.exit(f"[regimes] no honest-cell run records found in {runs_dir}")
    out["data_note"] = data_note
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[regimes] wrote {args.out}", flush=True)


if __name__ == "__main__":
    main()
