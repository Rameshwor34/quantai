"""Replay statistical input checks on existing local artifacts without training or writing data.

The JSON printed to stdout contains only aggregate diagnostics, relative file names and counts.
A missing companion artifact or invalid observation contract fails the audit.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.backtest.attribution import break_even_cost_bps  # noqa: E402
from quantai.mine.h4 import h4_test  # noqa: E402
from quantai.validate.bootstrap import paired_block_bootstrap_gap  # noqa: E402
from quantai.validate.inputs import finite_matrix  # noqa: E402
from quantai.validate.pbo import probability_of_backtest_overfitting  # noqa: E402
from quantai.validate.spa import spa_test  # noqa: E402

MODELS = ("momentum", "ridge", "lightgbm", "lstm")
HONEST = "|pit|pwf|5|"
SEED = "42"
PERIODS = {"crypto": 365, "equities": 252}


def audit_return_panel(path: Path, *, draws: int, blocks: int) -> dict:
    market = path.stem.removeprefix("trial_net_")
    if market not in PERIODS:
        raise ValueError(f"unsupported market: {market}")
    net = pd.read_parquet(path).astype(float)
    gross = pd.read_parquet(path.with_name(f"trial_gross_{market}.parquet")).astype(float)
    turn = pd.read_parquet(path.with_name(f"trial_turnover_{market}.parquet")).astype(float)
    for name, panel in (("net", net), ("gross", gross), ("turnover", turn)):
        finite_matrix(panel, name)
        if not panel.index.equals(net.index) or not panel.columns.equals(net.columns):
            raise ValueError(f"{name} panel does not match net observation/configuration labels")
    if (turn < 0).any().any():
        raise ValueError("turnover must be nonnegative")

    config = [c for c in net.columns if HONEST in c]
    benchmark = net[f"one_over_n{HONEST}{SEED}"]
    strategies = pd.DataFrame({m: net[f"{m}{HONEST}{SEED}"] for m in MODELS})
    spa = spa_test(strategies, benchmark, n_boot=draws, seed=42)
    a, b = f"lightgbm{HONEST}{SEED}", f"ridge{HONEST}{SEED}"
    gap = paired_block_bootstrap_gap(net[a], net[b], n_boot=draws, periods_per_year=PERIODS[market], seed=42)
    pbo = probability_of_backtest_overfitting(net[config], n_blocks=blocks)
    return {
        "market": market,
        "observations": len(net),
        "configurations": len(net.columns),
        "complete_aligned_panels": True,
        "honest_pbo": pbo.to_dict(),
        "spa_consistent_p": spa.p_consistent,
        "h1_gap": gap["gap"],
        "h1_ci": [gap["ci_low"], gap["ci_high"]],
        "h1_excludes_zero": bool(gap["ci_low"] > 0 or gap["ci_high"] < 0),
        "lightgbm_linear_break_even_bps": break_even_cost_bps(gross[a], turn[a]),
    }


def run_audit(artifacts_dir: Path, data_dir: Path, *, draws: int = 2000, blocks: int = 16) -> dict:
    panels = sorted(artifacts_dir.rglob("trial_net_*.parquet"))
    monthly = sorted(data_dir.rglob("btc_monthly.parquet"))
    if not panels or not monthly:
        raise ValueError("audit requires saved trial return panels and BTC monthly data")
    result = {"scope": "replay of existing local artifacts only; not new external validation", "panels": [], "h4": []}
    for path in panels:
        row = audit_return_panel(path, draws=draws, blocks=blocks)
        result["panels"].append({"file": path.relative_to(artifacts_dir).as_posix(), **row})
    for path in monthly:
        row = h4_test(pd.read_parquet(path), data="replay", data_note="existing local artifacts")
        result["h4"].append({
            "file": path.relative_to(data_dir).as_posix(),
            "n_forecasts": row["design"]["n_forecasts"],
            "dm_statistic": row["dm_statistic"],
            "one_sided_p": row["p_value"],
            "rejected": row["rejected"],
        })
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--artifacts-dir", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--draws", type=int, default=2000)
    parser.add_argument("--blocks", type=int, default=16)
    args = parser.parse_args()
    print(json.dumps(run_audit(args.artifacts_dir, args.data_dir, draws=args.draws, blocks=args.blocks),
                     indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
