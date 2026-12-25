"""Independent graph aggregate reconciliation, not raw-data/model validation."""

import json

import pytest

from quantai.research.graph_aggregate_audit import MODELS, audit_graph_aggregate


def metric(value, n, positives):
    return {"f1_illicit": value, "pr_auc_illicit": value, "precision_illicit": value,
            "recall_illicit": value, "recall_at_top_k": value, "n": n,
            "n_illicit": positives, "top_k": positives}


@pytest.fixture
def graph(tmp_path):
    values = {m: (.6 if family == "gnn" else .3 if family == "tree" else .2) for m, family in MODELS.items()}
    pools = {name: {m: {str(s): metric(v, n, p) for s in range(5)} for m, v in values.items()}
             for name, n, p in (("pooled", 100, 10), ("post_drift", 40, 5))}
    board = []
    for i, (m, v) in enumerate(sorted(values.items(), key=lambda x: -x[1]), 1):
        board.append({"model": m, "family": MODELS[m], "rank": i, "f1_illicit": v, "f1_illicit_std": 0.0,
                      "pr_auc_illicit": v, "pr_auc_illicit_std": 0.0, "recall_at_top_k": v,
                      "recall_at_top_k_std": 0.0, "f1_post_drift": v, "f1_post_drift_std": 0.0,
                      "per_seed_f1": {str(s): v for s in range(5)}})
    h3 = {w: {"gap_mean": .3, "ci_low": .3, "ci_high": .3, "n_seeds": 5, "rejected_h3": True,
              "decision_valid": True, "decision_status": "eligible",
              "per_seed": [{"seed": s, "gnn_mean_f1": .6, "tree_mean_f1": .3, "gap": .3} for s in range(5)]}
          for w in pools}
    value = {"data": "synthetic", "seeds": list(range(5)), "threshold": .5,
             "protocol": {"version": "causal-graph-v2", "train_steps": [1, 34], "test_steps": [35, 49],
                          "drift_step": 43}, "per_model_seed": pools["pooled"],
             "per_model_seed_post_drift": pools["post_drift"], "leaderboard": board,
             "per_step": {"steps": list(range(35, 50)), "drift_step": 43,
                          "models": {m: {"f1_mean": [v]*15, "f1_std": [0.0]*15, "pr_auc_mean": [v]*15,
                                        "evaluated": [True]*15} for m, v in values.items()}},
             "h3": {**h3, "rejected": True}}
    (tmp_path / "btcx_metrics.json").write_text(json.dumps(value), encoding="utf-8")
    return tmp_path


def test_reconcile_full_grid(graph):
    r = audit_graph_aggregate(graph)
    assert r["model_seed_runs"] == 30
    assert r["h3"]["post_drift"]["rejected_h3"]
    assert r["known_support"]["pooled"]["known"] == 100


@pytest.mark.parametrize(("change", "message"), [
    ("support", "class support differs"),
    ("f1", "harmonic"),
    ("leaderboard", "aggregate mismatch"),
    ("h3", "aggregate mismatch"),
    ("curve", "curve"),
    ("seed", "seed/threshold"),
])
def test_reject_inconsistent_graph_report(graph, change, message):
    path = graph / "btcx_metrics.json"
    v = json.loads(path.read_text())
    if change == "support":
        v["per_model_seed"]["logistic"]["0"]["n"] += 1
    elif change == "f1":
        v["per_model_seed"]["logistic"]["0"]["f1_illicit"] = .3
    elif change == "leaderboard":
        v["leaderboard"][0]["pr_auc_illicit"] = .1
    elif change == "h3":
        v["h3"]["post_drift"]["gap_mean"] += .1
    elif change == "curve":
        v["per_step"]["models"]["gcn"]["f1_std"] = [0.0]
    else:
        v["seeds"][0] = 4
    path.write_text(json.dumps(v))
    with pytest.raises(ValueError, match=message):
        audit_graph_aggregate(graph)


def test_receipt_required(graph):
    with pytest.raises(ValueError, match="receipt required"):
        audit_graph_aggregate(graph, require_receipt=True)
