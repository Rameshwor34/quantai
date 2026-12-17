#!/usr/bin/env python
"""Run the BTC-X graph benchmark on the synthetic Elliptic-like graph.

Usage:  python scripts/run_btcx.py

Protocol: train steps 1-34, test steps 35-49, drift marker at t = 43, five seeds.
Models: logistic, random forest, LightGBM, GCN, GraphSAGE, EvolveGCN.
Outputs artifacts/btcx_metrics.json and adds the H3 verdict to artifacts/hypotheses.json.
The graph is SYNTHETIC (Elliptic's public counts and schema only; no Elliptic rows).
"""

from __future__ import annotations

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
    t0 = time.time()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    graph = load_btcx("synthetic")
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
    result["data_note"] = (
        "SYNTHETIC Elliptic-like graph (203,769 nodes / 234,355 edges / 49 steps / 23 features). "
        "Uses Elliptic's public counts and schema only. Contains no Elliptic rows. "
        "Licence-safe for the public demo."
    )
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
