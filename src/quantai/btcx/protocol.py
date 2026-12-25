"""BTC-X protocol: train t 1-34, test t 35-49, drift marker at t = 43, five seeds minimum.

Reports illicit-class F1, PR-AUC, recall at top-k and the per-step curve.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score

from quantai.btcx.data import DRIFT_STEP, TEST_MAX_STEP, TEST_MIN_STEP, TRAIN_MAX_STEP, BtcxGraph
from quantai.btcx.models import ALL_MODELS, GNN_MODELS, TREE_MODELS, train_and_score
from quantai.validate.bootstrap import mean_ci

PROTOCOL: dict[str, Any] = {
    "version": "causal-graph-v2",
    "train_steps": [1, TRAIN_MAX_STEP],
    "test_steps": [TEST_MIN_STEP, TEST_MAX_STEP],
    "drift_step": DRIFT_STEP,
    "min_seeds": 5,
    "default_seeds": [0, 1, 2, 3, 4],
    "primary_metric": "illicit F1",
    "threshold": 0.5,
    "recall_at_top_k": "k = number of illicit nodes in the evaluated set; expected recall across boundary ties",
    "graph_caveat": "causal edge messages and node degrees; supplied raw features are not audited for temporal provenance",
    "models": list(ALL_MODELS),
}


def binary_metrics(y_true: np.ndarray, prob: np.ndarray, threshold: float = 0.5) -> dict:
    """Illicit-class metrics. Positive class = illicit (label 1)."""
    y = np.asarray(y_true)
    p = np.asarray(prob, dtype=float)
    if y.ndim != 1 or p.ndim != 1 or y.shape != p.shape:
        raise ValueError("labels and probabilities must be aligned one-dimensional arrays")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("metrics require known binary labels")
    if not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("probabilities must be finite and in [0, 1]")
    if not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    y = y.astype(int)
    pos = y == 1
    n_pos = int(pos.sum())
    n = int(len(y))
    if n_pos == 0 or n == 0:
        return {
            "f1_illicit": 0.0,
            "pr_auc_illicit": 0.0,
            "precision_illicit": 0.0,
            "recall_illicit": 0.0,
            "recall_at_top_k": 0.0,
            "top_k": n_pos,
            "n": n,
            "n_illicit": n_pos,
        }
    pred = p >= threshold
    tp = int((pred & pos).sum())
    fp = int((pred & ~pos).sum())
    fn = int((~pred & pos).sum())
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    pr_auc = float(average_precision_score(y, p))
    k = n_pos
    # Expected recall under uniform tie-breaking at the top-k boundary.
    boundary = np.partition(p, n-k)[n-k]
    above, tied = p > boundary, p == boundary
    slots = k - int(above.sum())
    recall_at_k = float((pos[above].sum() + slots * pos[tied].mean()) / k)
    return {
        "f1_illicit": float(f1),
        "pr_auc_illicit": pr_auc,
        "precision_illicit": float(precision),
        "recall_illicit": float(recall),
        "recall_at_top_k": recall_at_k,
        "top_k": int(k),
        "n": n,
        "n_illicit": n_pos,
    }


def evaluate_test_predictions(
    graph: BtcxGraph,
    test_idx: np.ndarray,
    prob: np.ndarray,
    threshold: float = 0.5,
) -> dict:
    """Pooled, pre-drift (35-42), post-drift (43-49) and per-step metrics for one run."""
    test_idx = np.asarray(test_idx)
    if (test_idx.ndim != 1 or not np.issubdtype(test_idx.dtype, np.integer) or
        len(np.unique(test_idx)) != len(test_idx) or (test_idx < 0).any() or
        (test_idx >= graph.n_nodes).any()):
        raise ValueError("test indices must be unique, integral and within the graph")
    expected = np.flatnonzero(np.isin(graph.labels, [0, 1]) & (graph.step >= TEST_MIN_STEP) &
                              (graph.step <= TEST_MAX_STEP))
    if not np.array_equal(np.sort(test_idx), expected):
        raise ValueError("predictions must cover exactly the known registered test nodes")
    steps = graph.step[test_idx]
    y = graph.labels[test_idx]
    p = np.asarray(prob, dtype=float)
    from quantai.btcx.diagnostics import probability_diagnostics

    pooled = binary_metrics(y, p, threshold)
    pre = steps <= DRIFT_STEP - 1
    post = steps >= DRIFT_STEP
    out = {
        "pooled": pooled,
        "pre_drift": binary_metrics(y[pre], p[pre], threshold) if pre.any() else None,
        "post_drift": binary_metrics(y[post], p[post], threshold) if post.any() else None,
        "per_step": {},
        "probability_diagnostics": {
            "pooled": probability_diagnostics(y, p) if len(y) else None,
            "pre_drift": probability_diagnostics(y[pre], p[pre]) if pre.any() else None,
            "post_drift": probability_diagnostics(y[post], p[post]) if post.any() else None,
        },
    }
    for t in range(TEST_MIN_STEP, TEST_MAX_STEP + 1):
        m = steps == t
        if m.any():
            out["per_step"][str(t)] = binary_metrics(y[m], p[m], threshold)
    return out


def _clean(obj):
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def _h3_test(per_model_seed: dict[str, dict[int, dict]], seeds: list[int]) -> dict:
    """GNN family vs tree family, paired by seed, on post-drift and full test-window F1."""
    out: dict[str, Any] = {}
    for window in ("post_drift", "pooled"):
        gaps: list[float] = []
        rows: list[dict] = []
        complete = True
        for s in seeds:
            all_entries = [per_model_seed.get(m, {}).get(s, {}).get(window) for m in (*GNN_MODELS, *TREE_MODELS)]
            if any(e is None or e["n_illicit"] <= 0 or e["n"] <= e["n_illicit"] for e in all_entries):
                complete = False
            g_vals = [e["f1_illicit"] for m in GNN_MODELS
                      if (e := per_model_seed.get(m, {}).get(s, {}).get(window)) is not None]
            t_vals = [e["f1_illicit"] for m in TREE_MODELS
                      if (e := per_model_seed.get(m, {}).get(s, {}).get(window)) is not None]
            if not g_vals or not t_vals:
                continue
            gap = float(np.mean(g_vals) - np.mean(t_vals))
            gaps.append(gap)
            rows.append({"seed": int(s), "gnn_mean_f1": float(np.mean(g_vals)), "tree_mean_f1": float(np.mean(t_vals)), "gap": gap})
        ci = mean_ci(gaps, alpha=0.05)
        decision_valid = complete and len(gaps) >= PROTOCOL["min_seeds"] and len(gaps) == len(seeds)
        rejected = bool(decision_valid and np.isfinite(ci["ci_low"]) and ci["ci_low"] > 0.0)
        out[window] = {
            "decision_valid": bool(decision_valid),
            "decision_status": "eligible" if decision_valid else "exploratory: incomplete families, class support, or seed coverage",
            "gap_mean": ci["mean"],
            "ci_low": ci["ci_low"],
            "ci_high": ci["ci_high"],
            "n_seeds": ci["n"],
            "rejected_h3": rejected,
            "per_seed": rows,
        }
    # Primary decision uses post-drift window (H3 says "after the regime shift").
    out["rejected"] = bool(out.get("post_drift", {}).get("rejected_h3", False))
    out["decision_window"] = "post_drift (steps 43-49)"
    out["decision_valid"] = out["post_drift"]["decision_valid"]
    out["rule"] = "H3 rejected only with all registered GNN/tree models, at least five paired seeds, and a 95% CI above 0"
    return out


def run_btcx_benchmark(
    graph: BtcxGraph,
    *,
    models: list[str] | None = None,
    seeds: list[int] | None = None,
    threshold: float = 0.5,
    progress: bool = False,
    **train_kwargs,
) -> dict:
    """Run every model on every seed and build the leaderboard, per-step curve and H3 test."""
    models = list(ALL_MODELS if models is None else models)
    selected_seeds = list(PROTOCOL["default_seeds"] if seeds is None else seeds)
    if not models or len(set(models)) != len(models) or not set(models) <= set(ALL_MODELS):
        raise ValueError("models must be a nonempty unique subset of the registered models")
    if not selected_seeds or any(isinstance(s, bool) or not isinstance(s, (int, np.integer))
                                or s < 0 or s > 2**31-1 for s in selected_seeds):
        raise ValueError("seeds must be nonempty nonnegative 32-bit integers")
    seeds = [int(s) for s in selected_seeds]
    if len(set(seeds)) != len(seeds):
        raise ValueError("duplicate seeds cannot be independent repetitions")
    if not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    per_model_seed: dict[str, dict[int, dict]] = {m: {} for m in models}
    for m in models:
        for s in seeds:
            if progress:
                print(f"[btcx] {m} seed={s} ...", flush=True)
            test_idx, prob = train_and_score(m, graph, seed=s, **train_kwargs)
            ev = evaluate_test_predictions(graph, test_idx, prob, threshold=threshold)
            per_model_seed[m][s] = ev
    return consolidate_btcx_benchmark(graph, models=models, seeds=seeds, threshold=threshold,
                                      per_model_seed=per_model_seed, train_kwargs=train_kwargs)


def consolidate_btcx_benchmark(graph: BtcxGraph, *, models: list[str], seeds: list[int], threshold: float,
                               per_model_seed: dict[str, dict[int, dict]], train_kwargs: dict | None = None) -> dict:
    """Pure aggregate consolidation shared by uninterrupted and resumable executions."""
    if set(per_model_seed) != set(models) or any(set(per_model_seed[m]) != set(seeds) for m in models):
        raise ValueError("consolidation requires exact complete requested model/seed grid")
    per_step_f1: dict[str, dict[str, list[float]]] = {m: {} for m in models}
    for m in models:
        for s in seeds:
            for st, mets in per_model_seed[m][s]["per_step"].items():
                per_step_f1[m].setdefault(st, []).append(float(mets["f1_illicit"]))
    leaderboard: list[dict] = []
    for m in models:
        pooled_f1 = [per_model_seed[m][s]["pooled"]["f1_illicit"] for s in seeds]
        pooled_ap = [per_model_seed[m][s]["pooled"]["pr_auc_illicit"] for s in seeds]
        pooled_rk = [per_model_seed[m][s]["pooled"]["recall_at_top_k"] for s in seeds]
        post_f1 = [
            per_model_seed[m][s]["post_drift"]["f1_illicit"]
            for s in seeds
            if per_model_seed[m][s]["post_drift"] is not None
        ]
        pre_f1 = [
            per_model_seed[m][s]["pre_drift"]["f1_illicit"]
            for s in seeds
            if per_model_seed[m][s]["pre_drift"] is not None
        ]
        row = {
            "model": m,
            "family": "gnn" if m in GNN_MODELS else ("tree" if m in TREE_MODELS else "linear"),
            "f1_illicit": float(np.mean(pooled_f1)),
            "f1_illicit_std": float(np.std(pooled_f1, ddof=1)) if len(pooled_f1) > 1 else 0.0,
            "pr_auc_illicit": float(np.mean(pooled_ap)),
            "pr_auc_illicit_std": float(np.std(pooled_ap, ddof=1)) if len(pooled_ap) > 1 else 0.0,
            "recall_at_top_k": float(np.mean(pooled_rk)),
            "recall_at_top_k_std": float(np.std(pooled_rk, ddof=1)) if len(pooled_rk) > 1 else 0.0,
            "f1_pre_drift": float(np.mean(pre_f1)) if pre_f1 else None,
            "f1_post_drift": float(np.mean(post_f1)) if post_f1 else None,
            "f1_post_drift_std": float(np.std(post_f1, ddof=1)) if len(post_f1) > 1 else 0.0,
            "per_seed_f1": {str(s): float(per_model_seed[m][s]["pooled"]["f1_illicit"]) for s in seeds},
        }
        leaderboard.append(row)
    leaderboard.sort(key=lambda r: r["f1_illicit"], reverse=True)
    for rank, row in enumerate(leaderboard, start=1):
        row["rank"] = rank

    step_list = [str(t) for t in range(TEST_MIN_STEP, TEST_MAX_STEP + 1)]
    per_step: dict[str, dict[str, list[float]]] = {}
    for m in models:
        per_step[m] = {
            "evaluated": [bool(per_step_f1[m].get(s)) for s in step_list],
            "f1_mean": [float(np.mean(per_step_f1[m].get(s, [0.0]))) for s in step_list],
            "f1_std": [
                float(np.std(per_step_f1[m].get(s, [0.0]), ddof=1)) if len(per_step_f1[m].get(s, [])) > 1 else 0.0
                for s in step_list
            ],
            "pr_auc_mean": [
                float(np.mean([per_model_seed[m][sd]["per_step"].get(s, {}).get("pr_auc_illicit", 0.0) for sd in seeds]))
                for s in step_list
            ],
        }
    h3 = _h3_test(per_model_seed, seeds)
    if threshold != PROTOCOL["threshold"] or train_kwargs:
        reason = ("threshold differs from registered threshold" if threshold != PROTOCOL["threshold"]
                  else "training hyperparameters explicitly overridden")
        for window in ("pooled", "post_drift"):
            h3[window].update(decision_valid=False, rejected_h3=False,
                              decision_status=f"exploratory: {reason}")
        h3.update(decision_valid=False, rejected=False)
    result = {
        "protocol": PROTOCOL,
        "graph": graph.summary(),
        "seeds": seeds,
        "threshold": threshold,
        "leaderboard": leaderboard,
        "per_step": {"steps": [int(t) for t in step_list], "drift_step": DRIFT_STEP,
                     "missing_value_convention": "legacy numeric zero placeholder; use evaluated mask",
                     "models": per_step},
        "h3": h3,
        "per_model_seed": {
            m: {str(s): per_model_seed[m][s]["pooled"] for s in seeds} for m in models
        },
        "probability_diagnostics_by_model_seed": {
            m: {str(s): per_model_seed[m][s]["probability_diagnostics"] for s in seeds} for m in models
        },
        "per_model_seed_post_drift": {
            m: {str(s): per_model_seed[m][s]["post_drift"] for s in seeds} for m in models
        },
    }
    return _clean(result)
