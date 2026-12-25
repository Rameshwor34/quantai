"""Descriptive BTC-X diagnostics; no model fitting or prediction threshold selection."""

from __future__ import annotations

import numpy as np

from quantai.btcx.data import BtcxGraph, oriented_edges
from quantai.btcx.protocol import binary_metrics


def temporal_support(graph: BtcxGraph) -> dict:
    """Count observed labels and temporal edge types, without treating unknowns as negatives."""
    src, dst = graph.edges.T
    lag = graph.step[dst] - graph.step[src]
    a_src, a_dst = oriented_edges(graph)
    degree = np.bincount(a_dst, minlength=graph.n_nodes)
    rows = []
    for t in range(1, 50):
        m = graph.step == t
        n = int(m.sum())
        pos = int(np.sum(graph.labels[m] == 1))
        neg = int(np.sum(graph.labels[m] == 0))
        known = pos + neg
        rows.append({
            "step": t, "nodes": n, "known": known, "unknown": n - known,
            "illicit": pos, "licit": neg,
            "label_coverage": known / n if n else None,
            "known_illicit_prevalence": pos / known if known else None,
            "causal_zero_in_degree_share": float(np.mean(degree[m] == 0)) if n else None,
            "mean_causal_in_degree": float(degree[m].mean()) if n else None,
        })
    vals, counts = np.unique(lag, return_counts=True)
    return {
        "version": "temporal-support-v1",
        "edge_semantics": "raw signed lag = destination step minus source step; causal edges reoriented",
        "raw_edges": int(len(src)), "raw_forward": int(np.sum(lag > 0)),
        "raw_backward": int(np.sum(lag < 0)), "raw_same_step": int(np.sum(lag == 0)),
        "raw_self_loops": int(np.sum(src == dst)),
        "raw_signed_lag_counts": {str(int(v)): int(c) for v, c in zip(vals, counts)},
        "causal_arcs": int(len(a_src)),
        "causal_backward": int(np.sum(graph.step[a_dst] < graph.step[a_src])),
        "per_step": rows,
        "caveat": "Known-label prevalence is conditional on observed labels, not population prevalence.",
    }


def feature_drift(graph: BtcxGraph, *, bins: int = 10) -> dict:
    """Compare train-reference quantile-bin distributions with pre/post registered windows.

    Jensen-Shannon divergence uses base-2 logarithms and lies in [0,1].
    Repeated quantile cuts collapse; a constant training feature gets two strict
    tail bins and an exact equality bin. No test observations determine bin cuts.
    """
    if isinstance(bins, bool) or not isinstance(bins, int) or not 2 <= bins <= 50:
        raise ValueError("bins must be an integer in [2, 50]")
    masks = [(graph.step >= 1) & (graph.step <= 34),
             (graph.step >= 35) & (graph.step <= 42),
             (graph.step >= 43) & (graph.step <= 49)]
    if not all(m.any() for m in masks):
        raise ValueError("all three temporal windows need observations")
    rows = []
    for fi in range(graph.n_features):
        x = graph.features[:, fi]
        tr, pre, post = [x[m] for m in masks]
        if not all(np.isfinite(a).all() for a in (tr, pre, post)):
            raise ValueError("features must be finite")
        cuts = np.unique(np.quantile(tr, np.linspace(0, 1, bins + 1)[1:-1]))
        constant = bool(tr.min() == tr.max())
        if constant:
            indices = [np.where(a < tr[0], 0, np.where(a == tr[0], 1, 2)) for a in (tr, pre, post)]
            nbin = 3
        else:
            indices = [np.searchsorted(cuts, a, side="right") for a in (tr, pre, post)]
            nbin = len(cuts) + 1
        counts = [np.bincount(i, minlength=nbin) for i in indices]
        p, q, r = [c / c.sum() for c in counts]

        def js(a, b):
            mid = (a + b) / 2
            ma, mb = a > 0, b > 0
            return float(0.5 * (np.sum(a[ma] * np.log2(a[ma] / mid[ma]))
                                + np.sum(b[mb] * np.log2(b[mb] / mid[mb]))))

        rows.append({"feature": f"f{fi}", "train_constant": constant,
                     "train_cuts": [float(c) for c in cuts],
                     "train_counts": counts[0].tolist(), "pre_counts": counts[1].tolist(),
                     "post_counts": counts[2].tolist(),
                     "js_pre_vs_train": js(p, q), "js_post_vs_train": js(p, r),
                     "post_outside_train_range": float(np.mean((post < tr.min()) | (post > tr.max())))})
    rows.sort(key=lambda row: (-row["js_post_vs_train"], row["feature"]))
    return {"version": "train-quantile-js-v1", "reference": [1, 34], "pre": [35, 42],
            "post": [43, 49], "rows": rows,
            "note": "Descriptive covariate shift only; no claim of causation or model performance."}


def probability_diagnostics(y_true: np.ndarray, prob: np.ndarray, *, bins: int = 10) -> dict:
    """Known-label probability quality, support and fixed reliability bins.

    Brier score is exact. Reliability-bin means give descriptive ECE, not
    a calibrated model, uncertainty interval, or exact Brier decomposition.
    """
    binary_metrics(y_true, prob)  # shared strict probability/label validation
    if isinstance(bins, bool) or not isinstance(bins, int) or not 2 <= bins <= 100:
        raise ValueError("bins must be an integer in [2, 100]")
    y, p = np.asarray(y_true, dtype=float), np.asarray(prob, dtype=float)
    if len(y) == 0:
        raise ValueError("probability diagnostics need known labels")
    idx = np.minimum(np.floor(p * bins).astype(int), bins - 1)
    rows, ece = [], 0.0
    for i in range(bins):
        m = idx == i
        n = int(m.sum())
        pred, obs = (float(p[m].mean()), float(y[m].mean())) if n else (None, None)
        if n:
            ece += n / len(y) * abs(pred - obs)
        rows.append({"lower": i / bins, "upper": (i + 1) / bins, "n": n,
                     "mean_probability": pred, "observed_fraction": obs})
    prevalence = float(y.mean())
    brier = float(np.mean((p - y)**2))
    baseline = prevalence * (1 - prevalence)
    return {"version": "known-label-calibration-v1", "n": len(y), "n_positive": int(y.sum()),
            "n_negative": int(len(y) - y.sum()), "known_positive_fraction": prevalence,
            "brier_score": brier, "observed_climatology_brier": baseline,
            "observed_climatology_relative_skill": 1 - brier / baseline if baseline > 0 else None,
            "mean_probability": float(p.mean()), "ece": ece, "bins": rows,
            "note": "Conditional on known labels. Climatology uses evaluated labels as descriptive reference only, not held-out forecast."}
