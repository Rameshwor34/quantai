#!/usr/bin/env python
"""Run the BTC-X graph benchmark (synthetic demo graph, or the real Elliptic data set).

Usage:  python scripts/run_btcx.py                         # synthetic, licence-safe demo
        QUANTAI_ARTIFACTS_DIR=artifacts/real python scripts/run_btcx.py --data elliptic
                                                           # real Elliptic (Kaggle, CC BY-NC-ND 4.0)

Protocol: train steps 1-34, test steps 35-49, drift marker at t = 43, five seeds.
Models: logistic, random forest, LightGBM, GCN, GraphSAGE, EvolveGCN.
Outputs artifacts/btcx_metrics.json and adds the H3 verdict to artifacts/hypotheses.json.
The demo graph is SYNTHETIC (Elliptic's public counts and schema only; no Elliptic rows). With
--data elliptic the outputs hold aggregate metrics only (F1, PR-AUC, recall, per-step curves);
no node, edge or feature row is written. Keep real-data outputs in a separate artifacts directory.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.btcx.data import load_btcx  # noqa: E402
from quantai.btcx.models import ALL_MODELS  # noqa: E402
from quantai.btcx.protocol import PROTOCOL, run_btcx_benchmark  # noqa: E402
from quantai.config import ARTIFACTS_DIR  # noqa: E402


def native(obj):
    if isinstance(obj, dict):
        return {str(k): native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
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
    return obj


def main() -> None:
    ap = argparse.ArgumentParser(description="BTC-X graph benchmark")
    ap.add_argument("--data", choices=("synthetic", "elliptic"), default="synthetic")
    ap.add_argument("--exploratory", action="store_true", help="bounded, non-registered run; JSON to stdout")
    ap.add_argument("--checkpoint", type=Path, help="explicit new/resumable aggregate checkpoint")
    ap.add_argument("--models", nargs="+", choices=ALL_MODELS, default=None)
    ap.add_argument("--seeds", nargs="+", type=int, default=None)
    ap.add_argument("--max-nodes-per-step", type=int, default=None)
    ap.add_argument("--sample-seed", type=int, default=None)
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--hidden", type=int, default=None)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--fit-end", type=int, default=None)
    ap.add_argument("--max-pairs", type=int, default=None)
    args = ap.parse_args()
    if args.exploratory:
        from quantai.btcx.exploratory import run_exploratory

        if args.checkpoint is None:
            ap.error("--exploratory requires an explicit --checkpoint")
        if args.checkpoint.resolve().name in {"hypotheses.json", "btcx_metrics.json"}:
            ap.error("exploratory checkpoints cannot overwrite registered artifacts")
        graph = load_btcx(args.data)
        result = run_exploratory(
            graph, models=args.models if args.models is not None else ["logistic"],
            seeds=args.seeds if args.seeds is not None else [0],
            checkpoint=args.checkpoint,
            max_nodes_per_step=args.max_nodes_per_step if args.max_nodes_per_step is not None else 200,
            sample_seed=args.sample_seed if args.sample_seed is not None else 0,
            epochs=args.epochs if args.epochs is not None else 3,
            hidden=args.hidden if args.hidden is not None else 8,
            calibrate=args.calibrate, fit_end=args.fit_end if args.fit_end is not None else 27,
            max_pairs=args.max_pairs,
        )
        print(json.dumps(native(result), indent=1, allow_nan=False))
        return
    if any(v is not None for v in (args.checkpoint, args.models, args.seeds, args.max_nodes_per_step,
                                    args.sample_seed, args.epochs, args.hidden, args.fit_end, args.max_pairs)) or args.calibrate:
        ap.error("experimental options require --exploratory")
    t0 = time.time()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    graph = load_btcx(args.data)
    print(f"[btcx] graph: {graph.summary()}", flush=True)
    seeds = [0, 1, 2, 3, 4]
    result = run_btcx_benchmark(
        graph,
        models=list(ALL_MODELS),
        seeds=seeds,
        threshold=0.5,
        progress=True,
    )
    result["generated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    if args.data == "synthetic":
        result["data_note"] = (
            "SYNTHETIC Elliptic-like graph (203,769 nodes / 234,355 edges / 49 steps / 23 features). "
            "Uses Elliptic's public counts and schema only. Contains no Elliptic rows. "
            "Licence-safe for the public demo."
        )
    else:
        result["data_note"] = (
            "REAL Elliptic data set (Weber et al. 2019; Kaggle ellipticco/elliptic-data-set, CC BY-NC-ND 4.0). "
            "Aggregate metrics only: no node, edge or feature rows. Labels are partial (most nodes unknown) and "
            "features are anonymised: no claims about individuals."
        )
    result["data"] = args.data
    result["protocol"] = PROTOCOL
    out = ARTIFACTS_DIR / "btcx_metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(native(result), fh, indent=1, allow_nan=False)

    # Merge H3 into the hypotheses file.
    hyp_path = ARTIFACTS_DIR / "hypotheses.json"
    hyp = {}
    if hyp_path.exists():
        hyp = json.loads(hyp_path.read_text(encoding="utf-8"))
    h3 = dict(result["h3"])
    h3["leaderboard"] = [
        {
            "rank": row["rank"],
            "model": row["model"],
            "family": row["family"],
            "f1_illicit": row["f1_illicit"],
            "f1_illicit_std": row["f1_illicit_std"],
            "pr_auc_illicit": row["pr_auc_illicit"],
            "recall_at_top_k": row["recall_at_top_k"],
            "f1_pre_drift": row["f1_pre_drift"],
            "f1_post_drift": row["f1_post_drift"],
            "f1_post_drift_std": row["f1_post_drift_std"],
        }
        for row in result["leaderboard"]
    ]
    h3["protocol"] = {
        "train_steps": [1, 34],
        "test_steps": [35, 49],
        "drift_step": 43,
        "seeds": seeds,
        "primary_metric": "illicit-class F1",
        "threshold": 0.5,
        "graph": result["graph"],
    }
    h3["data_note"] = result["data_note"]
    hyp["H3"] = h3
    hyp["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    hyp_path.write_text(json.dumps(native(hyp), indent=1, allow_nan=False), encoding="utf-8")

    lb = result["leaderboard"]
    best = lb[0]
    print(
        f"[btcx] done in {time.time() - t0:.0f}s | best={best['model']} F1={best['f1_illicit']:.3f} "
        f"| H3 rejected={result['h3']['rejected']} gap={result['h3']['post_drift']['gap_mean']:.3f} "
        f"CI=[{result['h3']['post_drift']['ci_low']:.3f}, {result['h3']['post_drift']['ci_high']:.3f}]",
        flush=True,
    )


if __name__ == "__main__":
    main()
