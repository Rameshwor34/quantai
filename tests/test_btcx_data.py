"""BTC-X: synthetic graph schema/counts, binary metrics and the data loader."""

from __future__ import annotations

import numpy as np
import pytest

from quantai.btcx.protocol import PROTOCOL, binary_metrics


def test_binary_metrics_hand_computed():
    y = np.array([1, 1, 0, 0])
    p = np.array([0.9, 0.4, 0.6, 0.1])
    m = binary_metrics(y, p, threshold=0.5)
    # prediction: [1, 0, 1, 0] -> tp=1, fp=1, fn=1, tn=1
    assert m["precision_illicit"] == pytest.approx(0.5)
    assert m["recall_illicit"] == pytest.approx(0.5)
    assert m["f1_illicit"] == pytest.approx(0.5)
    # top-k with k = 2 positives -> top 2 by score: 0.9 (pos), 0.6 (neg) -> recall 0.5
    assert m["recall_at_top_k"] == pytest.approx(0.5)
    assert m["top_k"] == 2 and m["n_illicit"] == 2
    # average precision: (1/1 + 2/3) / 2
    assert m["pr_auc_illicit"] == pytest.approx((1.0 + 2.0 / 3.0) / 2.0)


def test_binary_metrics_edge_cases():
    empty = binary_metrics(np.array([0, 0, 0]), np.array([0.1, 0.2, 0.3]))
    assert empty["f1_illicit"] == 0.0 and empty["n_illicit"] == 0
    perfect = binary_metrics(np.array([1, 0, 1, 0]), np.array([0.99, 0.01, 0.98, 0.02]))
    assert perfect["f1_illicit"] == pytest.approx(1.0)
    assert perfect["recall_at_top_k"] == pytest.approx(1.0)


def test_protocol_constants():
    assert PROTOCOL["train_steps"] == [1, 34]
    assert PROTOCOL["test_steps"] == [35, 49]
    assert PROTOCOL["drift_step"] == 43
    assert PROTOCOL["min_seeds"] >= 5
    assert len(PROTOCOL["default_seeds"]) >= 5
    assert set(PROTOCOL["models"]) == {"logistic", "random_forest", "lightgbm", "gcn", "graphsage", "evolvegcn"}


def test_synthetic_graph_schema_and_counts():
    from quantai.btcx.data import load_btcx

    try:
        g = load_btcx("synthetic")
    except FileNotFoundError:
        pytest.skip("synthetic BTC-X data not built (run scripts/build_demo_data.py)")
    s = g.summary()
    assert s["n_nodes"] == 203_769
    assert s["n_edges"] == 234_355
    assert s["n_steps"] == 49
    assert s["n_features"] == 23
    assert s["drift_step"] == 43
    assert s["train_steps"] == [1, 34] and s["test_steps"] == [35, 49]
    assert s["n_illicit"] + s["n_licit"] + s["n_unknown"] == s["n_nodes"]
    # labelled nodes exist in train and test windows
    train_lab = (g.step <= 34) & (g.labels >= 0)
    test_lab = (g.step >= 35) & (g.labels >= 0)
    assert train_lab.sum() > 0 and test_lab.sum() > 0
    # labels only 0, 1 or -1 (unknown)
    assert set(np.unique(g.labels).tolist()) <= {-1, 0, 1}
