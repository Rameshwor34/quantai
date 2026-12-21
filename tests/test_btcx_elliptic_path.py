"""Real-Elliptic code path on a tiny made-up file set in the Kaggle CSV layout (no Elliptic rows)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.btcx.data import ensure_elliptic_parquet, load_btcx
from quantai.btcx.protocol import run_btcx_benchmark


def _fake_kaggle_layout(base: Path, n_per_step: int = 30, n_feat: int = 6) -> None:
    rng = np.random.default_rng(0)
    d = base / "raw" / "kaggle" / "elliptic" / "elliptic-data-set" / "elliptic_bitcoin_dataset"
    d.mkdir(parents=True)
    rows, classes = [], []
    tx = 1_000_000
    for step in range(1, 50):
        for _ in range(n_per_step):
            label = rng.choice(["1", "2", "unknown"], p=[0.1, 0.4, 0.5])
            x = rng.normal(0, 1, n_feat) + (1.5 if label == "1" else 0.0)
            rows.append([tx, step, *x])
            classes.append([tx, label])
            tx += 7
    pd.DataFrame(rows).to_csv(d / "elliptic_txs_features.csv", header=False, index=False)
    pd.DataFrame(classes, columns=["txId", "class"]).to_csv(d / "elliptic_txs_classes.csv", index=False)
    ids = np.array([r[0] for r in rows])
    src = rng.choice(ids, 400)
    dst = rng.choice(ids, 400)
    pd.DataFrame({"txId1": src, "txId2": dst}).to_csv(d / "elliptic_txs_edgelist.csv", index=False)


def test_elliptic_path_converts_anon_download_and_runs(tmp_path: Path):
    _fake_kaggle_layout(tmp_path)
    out = ensure_elliptic_parquet(tmp_path)
    assert (out / "elliptic_nodes.parquet").exists()
    g = load_btcx("elliptic", data_dir=tmp_path)
    s = g.summary()
    assert s["name"] == "elliptic" and s["n_nodes"] == 49 * 30 and 0.3 < s["unknown_share"] < 0.7
    assert g.edges.max() < g.n_nodes  # txIds mapped to row positions
    res = run_btcx_benchmark(g, models=["logistic", "random_forest", "gcn"], seeds=[0, 1], epochs=5)
    assert {r["model"] for r in res["leaderboard"]} == {"logistic", "random_forest", "gcn"}
    assert "post_drift" in res["h3"]


def test_missing_elliptic_gives_download_hint(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="download_kaggle_anon"):
        ensure_elliptic_parquet(tmp_path)
