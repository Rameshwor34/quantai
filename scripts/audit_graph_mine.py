"""Read-only graph and conditional mining diagnostic replay, stdout JSON only."""

from __future__ import annotations

import argparse
import json

from quantai.btcx.data import load_btcx
from quantai.btcx.diagnostics import feature_drift, temporal_support
from quantai.config import DATA_DIR
from quantai.mine.diagnostics import operating_cost_scenario, sensitivity_sweep
from quantai.mine.simulator import simulate_miner


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["synthetic", "elliptic", "none"], default="synthetic")
    parser.add_argument("--skip-mine", action="store_true")
    args = parser.parse_args()
    result = {}
    if args.dataset != "none":
        if args.dataset == "elliptic":
            parquet_dir = DATA_DIR / "raw" / "elliptic" / "parquet"
            if not all((parquet_dir / f"elliptic_{name}.parquet").is_file() for name in ("nodes", "edges")):
                parser.error("read-only audit requires existing Elliptic parquet; no conversion performed")
        g = load_btcx(args.dataset)
        result["graph_diagnostics"] = {"graph": g.summary(), "temporal_support": temporal_support(g),
                                       "feature_drift": feature_drift(g)}
    if not args.skip_mine:
        result["mine_diagnostics"] = {
            "operating": operating_cost_scenario(47400., 134.68e12, .06, uptime=.95,
                                                  auxiliary_power_fraction=.10, fixed_cost_usd_day=1),
            "path_risk": simulate_miner()["path_risk"],
            "sensitivity": sensitivity_sweep(baseline={}, variants={
                "higher_tariff": {"tariff": .08}, "higher_difficulty_trend": {"diff_trend": .02}}),
        }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
