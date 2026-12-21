"""BTC-X graph loading and causal edge orientation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

from quantai.config import DATA_DIR

TRAIN_MAX_STEP = 34
TEST_MIN_STEP = 35
TEST_MAX_STEP = 49
DRIFT_STEP = 43


@dataclass
class BtcxGraph:
    tx_id: np.ndarray
    step: np.ndarray
    features: np.ndarray
    labels: np.ndarray
    edges: np.ndarray
    n_steps: int = 49
    drift_step: int = DRIFT_STEP
    name: str = "synthetic_elliptic_v1"

    @property
    def n_nodes(self) -> int:
        return int(len(self.tx_id))

    @property
    def n_edges(self) -> int:
        return int(len(self.edges))

    @property
    def n_features(self) -> int:
        return int(self.features.shape[1])

    def summary(self) -> dict:
        lab = self.labels
        return {
            "name": self.name,
            "n_nodes": self.n_nodes,
            "n_edges": self.n_edges,
            "n_steps": int(self.n_steps),
            "n_features": self.n_features,
            "n_illicit": int((lab == 1).sum()),
            "n_licit": int((lab == 0).sum()),
            "n_unknown": int((lab == -1).sum()),
            "unknown_share": float((lab == -1).mean()),
            "drift_step": int(self.drift_step),
            "train_steps": [1, TRAIN_MAX_STEP],
            "test_steps": [TEST_MIN_STEP, TEST_MAX_STEP],
        }


def load_btcx_from_frames(nodes: pd.DataFrame, edges: pd.DataFrame, *, name: str) -> BtcxGraph:
    """Build a BtcxGraph from nodes (tx_id, step, label, f*) and edges (src_tx, dst_tx)."""
    nodes = nodes.copy()
    if "tx_id" not in nodes.columns:
        nodes["tx_id"] = np.arange(len(nodes))
    feat_cols = [c for c in nodes.columns if c not in {"tx_id", "step", "label"}]
    features = nodes[feat_cols].to_numpy(dtype=np.float32)
    tx_ids = nodes["tx_id"].to_numpy(dtype=np.int64)
    edges_df = edges.copy()
    edges_df.columns = ["src_tx", "dst_tx"]
    if len(edges_df) and not np.issubdtype(edges_df["src_tx"].dtype, np.integer):
        # Elliptic uses txId values; map to row positions.
        id_map = {int(t): i for i, t in enumerate(tx_ids)}
        src = edges_df["src_tx"].map(id_map).to_numpy()
        dst = edges_df["dst_tx"].map(id_map).to_numpy()
    else:
        src = edges_df["src_tx"].to_numpy()
        dst = edges_df["dst_tx"].to_numpy()
    ok = ~pd.isna(src) & ~pd.isna(dst)
    src_i = src[ok].astype(np.int64)
    dst_i = dst[ok].astype(np.int64)
    # If tx ids are not 0..N-1, convert to positional ids.
    if len(tx_ids) and (tx_ids.min() != 0 or tx_ids.max() != len(tx_ids) - 1):
        id_map = {int(t): i for i, t in enumerate(tx_ids)}
        src_i = np.array([id_map.get(int(v), -1) for v in src_i], dtype=np.int64)
        dst_i = np.array([id_map.get(int(v), -1) for v in dst_i], dtype=np.int64)
    ok2 = (src_i >= 0) & (dst_i >= 0) & (src_i < len(nodes)) & (dst_i < len(nodes))
    edge_arr = np.column_stack([src_i[ok2], dst_i[ok2]]).astype(np.int64)
    n_steps = int(max(49, nodes["step"].max())) if len(nodes) else 49
    return BtcxGraph(
        tx_id=tx_ids,
        step=nodes["step"].to_numpy(dtype=int),
        features=features,
        labels=nodes["label"].to_numpy(dtype=int),
        edges=edge_arr,
        n_steps=n_steps,
        name=name,
    )


def ensure_elliptic_parquet(data_dir: str | Path | None = None) -> Path:
    """Return data/raw/elliptic/parquet, converting the Kaggle CSVs found anywhere under data/raw.

    Both downloaders work: ``download_data.py`` (token) unzips to data/raw/elliptic and
    ``download_kaggle_anon.py`` (no token) unzips to data/raw/kaggle/elliptic. The parquet copy is
    local and git-ignored like the CSVs; Elliptic rows are never published.
    """
    from quantai.data.loaders import load_elliptic

    base = Path(data_dir) if data_dir is not None else DATA_DIR
    out = base / "raw" / "elliptic" / "parquet"
    if (out / "elliptic_nodes.parquet").exists() and (out / "elliptic_edges.parquet").exists():
        return out
    found = sorted((base / "raw").rglob("elliptic_txs_features.csv"))
    if not found:
        raise FileNotFoundError(
            "Elliptic CSVs not found under data/raw. Run: python scripts/download_kaggle_anon.py --only elliptic "
            "(or scripts/download_data.py --dataset elliptic with a Kaggle token)"
        )
    load_elliptic(found[0].parent, out_dir=out)
    return out


def load_btcx(dataset: str = "synthetic", data_dir: str | Path | None = None) -> BtcxGraph:
    """Load BTC-X graph. ``synthetic`` reads data/processed/elliptic_synthetic; ``elliptic`` reads data/raw/elliptic."""
    base = Path(data_dir) if data_dir is not None else DATA_DIR
    if dataset in {"synthetic", "synthetic_elliptic_v1"}:
        d = base / "processed" / "elliptic_synthetic"
        name = "synthetic_elliptic_v1"
    elif dataset in {"elliptic", "real"}:
        d = ensure_elliptic_parquet(base)
        name = "elliptic"
    else:
        raise ValueError(f"unknown BTC-X dataset: {dataset}")
    nodes_p, edges_p = d / "elliptic_nodes.parquet", d / "elliptic_edges.parquet"
    if not nodes_p.exists() or not edges_p.exists():
        hint = "python scripts/build_demo_data.py" if dataset.startswith("synthetic") else "python scripts/download_data.py --dataset elliptic"
        raise FileNotFoundError(f"BTC-X parquet not found in {d}. Run: {hint}")
    nodes = pl.read_parquet(nodes_p).to_pandas()
    edges = pl.read_parquet(edges_p).to_pandas()
    return load_btcx_from_frames(nodes, edges, name=name)


def oriented_edges(graph: BtcxGraph) -> tuple[np.ndarray, np.ndarray]:
    """Causal message direction: from earlier step to later step; same-step edges go both ways.

    This keeps every node's message-passing inputs limited to nodes at time <= its own step.
    """
    src = graph.edges[:, 0]
    dst = graph.edges[:, 1]
    step = graph.step
    same = step[src] == step[dst]
    fwd = step[src] < step[dst]
    # reverse direction where source is later than destination
    back = step[src] > step[dst]
    out_src = np.concatenate([src[fwd], dst[back], src[same], dst[same]])
    out_dst = np.concatenate([dst[fwd], src[back], dst[same], src[same]])
    return out_src.astype(np.int64), out_dst.astype(np.int64)


def node_degrees(graph: BtcxGraph) -> np.ndarray:
    """Undirected degree per node."""
    deg = np.zeros(graph.n_nodes, dtype=np.float32)
    np.add.at(deg, graph.edges[:, 0], 1.0)
    np.add.at(deg, graph.edges[:, 1], 1.0)
    return deg


def node_feature_matrix(graph: BtcxGraph, include_degree: bool = True) -> np.ndarray:
    """Features for node-only models: raw features plus log1p(degree)."""
    x = graph.features.astype(np.float32)
    if include_degree:
        deg = np.log1p(node_degrees(graph)).reshape(-1, 1).astype(np.float32)
        x = np.concatenate([x, deg], axis=1)
    return x


def paper_graph_label_counts(graph: BtcxGraph) -> dict:
    """Label counts by step window (train 1-34, test 35-49, post-drift 43-49)."""
    out = {}
    for name, lo, hi in (("train", 1, TRAIN_MAX_STEP), ("test", TEST_MIN_STEP, TEST_MAX_STEP), ("post_drift", DRIFT_STEP, TEST_MAX_STEP)):
        m = (graph.step >= lo) & (graph.step <= hi)
        out[name] = {
            "nodes": int(m.sum()),
            "illicit": int((m & (graph.labels == 1)).sum()),
            "licit": int((m & (graph.labels == 0)).sum()),
            "unknown": int((m & (graph.labels == -1)).sum()),
        }
    return out
