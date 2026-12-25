"""Bounded exploratory BTC-X experiments, deliberately separate from registered H3."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import tempfile
from numbers import Integral
from pathlib import Path

import numpy as np

from quantai.btcx.data import BtcxGraph
from quantai.btcx.models import ALL_MODELS, train_and_score
from quantai.btcx.protocol import binary_metrics, evaluate_test_predictions

VERSION = "exploratory-btcx-v1"


def _json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def graph_identity(graph: BtcxGraph) -> str:
    """Hash graph content and ordering, not a mutable name or summary."""
    h = hashlib.sha256(_json([graph.name, graph.n_steps, graph.drift_step]))
    for a in (graph.tx_id, graph.step, graph.labels, graph.features, graph.edges):
        a = np.ascontiguousarray(a)
        h.update(_json([a.dtype.str, list(a.shape)]))
        h.update(memoryview(a.reshape(-1)).cast("B"))
    return h.hexdigest()


def bounded_graph(graph: BtcxGraph, *, max_nodes_per_step: int, seed: int = 0) -> BtcxGraph:
    """Label-blind deterministic sample by transaction identity per time step; induced edges only."""
    if isinstance(max_nodes_per_step, bool) or not isinstance(max_nodes_per_step, Integral) or not 1 <= max_nodes_per_step <= 5000:
        raise ValueError("node cap must be integer in [1, 5000]")
    if isinstance(seed, bool) or not isinstance(seed, Integral) or not 0 <= seed < 2**32:
        raise ValueError("sample seed must be uint32")
    rng = np.random.default_rng(int(seed))
    chosen = []
    for t in range(1, 50):
        idx = np.flatnonzero(graph.step == t)
        idx = idx[np.argsort(graph.tx_id[idx], kind="stable")]
        if len(idx) > max_nodes_per_step:
            idx = rng.choice(idx, int(max_nodes_per_step), replace=False)
        chosen.extend(idx.tolist())
    keep = np.asarray(sorted(chosen), dtype=int)
    if len(keep) == 0:
        raise ValueError("graph sample is empty")
    mapping = np.full(graph.n_nodes, -1, dtype=int)
    mapping[keep] = np.arange(len(keep))
    edges = mapping[graph.edges]
    edges = edges[(edges >= 0).all(axis=1)]
    return BtcxGraph(graph.tx_id[keep], graph.step[keep], graph.features[keep],
                     graph.labels[keep], edges, graph.n_steps, graph.drift_step,
                     f"{graph.name}:induced-per-step-{max_nodes_per_step}-seed-{seed}")


def select_development_threshold(y, prob) -> dict:
    """Fixed grid F1 selection; max F1, then closest to 0.5, then smaller threshold."""
    baseline = binary_metrics(y, prob)
    if not 0 < baseline["n_illicit"] < baseline["n"]:
        raise ValueError("threshold development requires both known classes")
    candidates = [i / 20 for i in range(1, 20)]
    scores = [(binary_metrics(y, prob, t)["f1_illicit"], t) for t in candidates]
    f1, threshold = min(scores, key=lambda row: (-row[0], abs(round(row[1] - .5, 8)), row[1]))
    return {"threshold": threshold, "development_f1": f1, "development_n": baseline["n"],
            "development_n_positive": baseline["n_illicit"],
            "selection_rule": "fixed grid .05 to .95 by .05; maximize F1; closest to .5 then lower"}


def imbalance_baselines(graph: BtcxGraph, *, fit_end: int) -> dict:
    """Fit constant prior from training labels; compare always-negative policy."""
    train = (graph.step <= fit_end) & np.isin(graph.labels, [0, 1])
    test = (graph.step >= 35) & np.isin(graph.labels, [0, 1])
    if not train.any() or not test.any():
        raise ValueError("baselines require known fit and test labels")
    prior = float(np.mean(graph.labels[train]))
    y = graph.labels[test]
    return {"fit_end": fit_end, "fit_known_positive_fraction": prior,
            "test_known_positive_fraction": float(np.mean(y)), "fit_known_n": int(train.sum()),
            "train_prior": binary_metrics(y, np.full(len(y), prior)),
            "always_negative": binary_metrics(y, np.zeros(len(y))),
            "brier_train_prior": float(np.mean((y - prior)**2)),
            "note": "Observed-label sample only; not population prevalence."}


def temporal_sensitivity(y, prob, steps, *, threshold: float = .5, block_size: int = 3,
                         draws: int = 200, seed: int = 42) -> dict:
    """Circular whole-time-step block resampling and leave-one-step-out F1.

    Descriptive conditional sensitivity, not calibrated deployment uncertainty.
    Empty steps remain explicit; the registered chronological test window is fixed.
    """
    y, p, t = np.asarray(y), np.asarray(prob), np.asarray(steps)
    binary_metrics(y, p, threshold)
    if t.shape != y.shape or not np.isin(t, np.arange(35, 50)).all() or not len(y):
        raise ValueError("aligned test steps 35–49 required")
    if not isinstance(block_size, int) or isinstance(block_size, bool) or not 1 <= block_size <= 15:
        raise ValueError("block_size must be integer 1–15")
    if not isinstance(draws, int) or isinstance(draws, bool) or not 1 <= draws <= 2000:
        raise ValueError("draws must be integer 1–2000")
    # Counts allow exact pooled F1 after resampling, without storing repeated nodes.
    pred, pos = p >= threshold, y == 1
    counts = np.array([[np.sum((t == s) & pred & pos), np.sum((t == s) & pred & ~pos),
                        np.sum((t == s) & ~pred & pos), np.sum((t == s) & ~pos)] for s in range(35, 50)])
    total = counts.sum(axis=0)

    def f1(c):
        tp, fp, fn, neg = c
        return float(2*tp/(2*tp+fp+fn)) if tp+fn > 0 and neg > 0 else None

    rng = np.random.default_rng(seed)
    vals, gaps = [], []
    pre, post = counts[:8], counts[8:]
    f_pre, f_post = f1(pre.sum(axis=0)), f1(post.sum(axis=0))
    for _ in range(draws):
        idx = (rng.integers(0, 15, size=(15+block_size-1)//block_size)[:, None] +
               np.arange(block_size)[None, :]).ravel()[:15] % 15
        value = f1(counts[idx].sum(axis=0))
        if value is not None:
            vals.append(value)
        # Resample blocks separately within each regime, never mix across drift marker.
        def draw_window(window):
            n = len(window)
            width = min(block_size, n)
            ix = (rng.integers(0, n, size=(n+width-1)//width)[:, None] +
                  np.arange(width)[None, :]).ravel()[:n] % n
            return f1(window[ix].sum(axis=0))
        a, b = draw_window(pre), draw_window(post)
        if a is not None and b is not None:
            gaps.append(b-a)
    return {"block_size": block_size, "draws": draws, "valid_draws": len(vals), "seed": seed,
            "descriptive_percentiles": np.quantile(vals, [.025, .5, .975]).tolist() if vals else None,
            "pre_drift_f1": f_pre, "post_drift_f1": f_post,
            "post_minus_pre_f1": f_post-f_pre if f_pre is not None and f_post is not None else None,
            "regime_gap_valid_draws": len(gaps),
            "regime_gap_descriptive_percentiles": np.quantile(gaps, [.025,.5,.975]).tolist() if gaps else None,
            "leave_one_step_out": {str(s): f1(total-counts[s-35]) for s in range(35, 50)},
            "note": "Resamples observed test steps, not training seeds or independent future regimes; not H3 inference."}


def _implementation_identity() -> dict:
    here = Path(__file__).parent
    h = hashlib.sha256()
    for name in ("data.py", "models.py", "protocol.py", "diagnostics.py", "exploratory.py"):
        h.update(name.encode())
        h.update((here/name).read_bytes())
    versions = {}
    for package in ("numpy", "torch", "scikit-learn", "lightgbm", "pandas", "polars"):
        versions[package] = importlib.metadata.version(package)
    return {"source_sha256": h.hexdigest(), "dependencies": versions}


def _persist(path: Path, manifest: dict, records: dict) -> None:
    payload = {"manifest": manifest, "records": records}
    data = _json({"payload": payload, "sha256": hashlib.sha256(_json(payload)).hexdigest()})
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name+".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def run_exploratory(graph: BtcxGraph, *, models: list[str], seeds: list[int],
                    checkpoint: str | Path, max_nodes_per_step: int = 200,
                    sample_seed: int = 0, epochs: int = 3, hidden: int = 8,
                    calibrate: bool = False, fit_end: int = 27,
                    max_pairs: int | None = None) -> dict:
    """Run bounded pairs, retaining only aggregate evaluations in an atomic checkpoint."""
    if not models or len(set(models)) != len(models) or not set(models) <= set(ALL_MODELS):
        raise ValueError("unknown or duplicate models")
    if not seeds or len(set(seeds)) != len(seeds) or any(
        isinstance(s, bool) or not isinstance(s, Integral) or not 0 <= s < 2**31 for s in seeds
    ):
        raise ValueError("seeds must be unique nonnegative int32")
    for name, value, limit in (("epochs", epochs, 20), ("hidden", hidden, 32)):
        if isinstance(value, bool) or not isinstance(value, Integral) or not 1 <= value <= limit:
            raise ValueError(f"{name} outside bounded range")
    if not isinstance(calibrate, bool) or isinstance(fit_end, bool) or not isinstance(fit_end, Integral) or not 1 <= fit_end <= 33:
        raise ValueError("development fit end must be 1–33")
    if max_pairs is not None and (isinstance(max_pairs, bool) or not isinstance(max_pairs, Integral) or max_pairs < 1):
        raise ValueError("max_pairs must be a positive integer")
    if len(models)*len(seeds) > 30:
        raise ValueError("exploratory run exceeds pair budget")
    seeds = [int(s) for s in seeds]
    g = bounded_graph(graph, max_nodes_per_step=max_nodes_per_step, seed=sample_seed)
    actual_fit = int(fit_end) if calibrate else 34
    manifest = {"version": VERSION, "graph_sha256": graph_identity(graph), "sample_sha256": graph_identity(g),
                "implementation": _implementation_identity(), "models": models, "seeds": seeds,
                "epochs": int(epochs), "hidden": int(hidden), "calibrate": calibrate, "fit_end": actual_fit,
                "max_nodes_per_step": int(max_nodes_per_step), "sample_seed": int(sample_seed)}
    path = Path(checkpoint)
    records = {}
    pairs = [(m,s) for m in models for s in seeds]
    keys = {f"{m}:{s}" for m,s in pairs}
    if path.exists():
        envelope = json.loads(path.read_text(encoding="utf-8"))
        payload = envelope["payload"]
        if hashlib.sha256(_json(payload)).hexdigest() != envelope["sha256"] or payload["manifest"] != manifest:
            raise ValueError("checkpoint integrity or exact experiment manifest mismatch")
        records = payload["records"]
        if not isinstance(records, dict) or not set(records) <= keys:
            raise ValueError("checkpoint contains unregistered pair keys")
    baselines = imbalance_baselines(g, fit_end=actual_fit)
    count = 0
    for m,s in pairs:
        key = f"{m}:{s}"
        if key in records:
            continue
        if max_pairs is not None and count >= max_pairs:
            break
        idx, p = train_and_score(m, g, seed=s, epochs=int(epochs), hidden=int(hidden),
                                 train_end=actual_fit, eval_start=actual_fit+1)
        expected = np.flatnonzero((g.step > actual_fit) & np.isin(g.labels, [0, 1]))
        if not np.array_equal(np.sort(idx), expected) or len(p) != len(idx):
            raise ValueError("incomplete or invalid exploratory evaluation coverage")
        y,t = g.labels[idx], g.step[idx]
        dev = t <= 34
        test = t >= 35
        selection = select_development_threshold(y[dev], p[dev]) if calibrate else None
        threshold = selection["threshold"] if selection else .5
        records[key] = {
            "threshold": threshold, "development": selection,
            "test": evaluate_test_predictions(g, idx[test], p[test], threshold),
            "temporal_sensitivity": temporal_sensitivity(y[test], p[test], t[test], threshold=threshold),
        }
        _persist(path, manifest, records)
        count += 1
    return {"manifest": manifest, "graph": g.summary(),
            "actual_split": {"fit": [1,actual_fit], "development": [actual_fit+1,34] if calibrate else None, "test": [35,49]},
            "baseline": baselines,
            "records": records, "complete": len(records) == len(pairs), "completed_pairs": len(records),
            "planned_pairs": len(pairs), "new_pairs": count, "decision_valid": False,
            "h3": {"decision_valid": False, "rejected": False, "decision_status": "exploratory only"},
            "note": "Induced graph changes topology and support; never a registered H3 evaluation."}
