"""Reconcile saved registered BTC-X aggregate results without loading any graph rows."""

from __future__ import annotations

import math
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t

from quantai.research.evidence_bundle import _strict_json
from quantai.research.replay import RECEIPT, verify_replay

MODELS = {"logistic": "linear", "random_forest": "tree", "lightgbm": "tree",
          "gcn": "gnn", "graphsage": "gnn", "evolvegcn": "gnn"}
METRICS = ("f1_illicit", "pr_auc_illicit", "precision_illicit", "recall_illicit", "recall_at_top_k")


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def close(a: float, b: float, field: str) -> None:
    require(math.isfinite(a) and math.isfinite(b)
            and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12), f"aggregate mismatch: {field}")


def validate_metric(m: dict, name: str) -> tuple[int, int]:
    n, positives, k = (m[key] for key in ("n", "n_illicit", "top_k"))
    require(all(type(v) is int for v in (n, positives, k)) and 0 <= positives <= n and k == positives,
            f"invalid class support: {name}")
    require(all(type(m[key]) in (int, float) and math.isfinite(m[key]) and 0 <= m[key] <= 1 for key in METRICS),
            f"invalid metric bounds: {name}")
    p, r = m["precision_illicit"], m["recall_illicit"]
    f1 = 2*p*r/(p+r) if p+r > 0 else 0.0
    close(m["f1_illicit"], f1, f"{name}/F1 harmonic identity")
    return n, positives


def audit_graph_aggregate(folder: Path, *, require_receipt: bool = False) -> dict:
    receipted = (folder / RECEIPT).is_file()
    require(receipted or not require_receipt, "graph replay receipt required")
    receipt = verify_replay(folder) if receipted else None
    require(not receipt or receipt["status"] == "complete", "graph replay incomplete")
    file = folder / "btcx_metrics.json"
    require(file.is_file() and not file.is_symlink() and file.stat().st_size <= 16*1024*1024,
            "missing/unsafe graph aggregate")
    data = _strict_json(file.read_bytes())
    require(data["data"] in {"synthetic", "elliptic"}, "unexpected graph source")
    require(data["seeds"] == [0, 1, 2, 3, 4] and data["threshold"] == .5, "not full registered seed/threshold grid")
    require(data["protocol"]["train_steps"] == [1, 34] and data["protocol"]["test_steps"] == [35, 49]
            and data["protocol"]["drift_step"] == 43, "registered chronology mismatch")
    current = data["protocol"].get("version") == "causal-graph-v2"
    if require_receipt:
        require(current, "receipted graph must use causal protocol")
    seeds = [str(s) for s in data["seeds"]]
    pools = {"pooled": data["per_model_seed"], "post_drift": data["per_model_seed_post_drift"]}
    supports = {}
    for w, pool in pools.items():
        require(set(pool) == set(MODELS), "incomplete registered model family")
        support = set()
        for m, rows in pool.items():
            require(set(rows) == set(seeds), "incomplete registered seed family")
            for s, mets in rows.items():
                support.add(validate_metric(mets, f"{m}/{s}/{w}"))
        require(len(support) == 1, "class support differs across models or seeds")
        n, p = support.pop()
        require(n > p > 0, "both known classes required for registered decision")
        supports[w] = {"known": n, "known_illicit": p}
    require(supports["post_drift"]["known"] <= supports["pooled"]["known"]
            and supports["post_drift"]["known_illicit"] <= supports["pooled"]["known_illicit"],
            "post-drift support exceeds pooled support")
    board = data["leaderboard"]
    require(len(board) == len(MODELS) and {r["model"] for r in board} == set(MODELS),
            "leaderboard model grid mismatch")
    require([r["rank"] for r in board] == list(range(1, len(board)+1))
            and [r["f1_illicit"] for r in board] == sorted((r["f1_illicit"] for r in board), reverse=True),
            "leaderboard rank mismatch")
    for row in board:
        m = row["model"]
        require(row["family"] == MODELS[m] and set(row["per_seed_f1"]) == set(seeds), "leaderboard family mismatch")
        for key in ("f1_illicit", "pr_auc_illicit", "recall_at_top_k"):
            vals = [pools["pooled"][m][s][key] for s in seeds]
            close(row[key], mean(vals), f"{m}/{key}")
            close(row[key+"_std"], stdev(vals), f"{m}/{key}_std")
        for s in seeds:
            close(row["per_seed_f1"][s], pools["pooled"][m][s]["f1_illicit"], f"{m}/{s}/F1")
        post = [pools["post_drift"][m][s]["f1_illicit"] for s in seeds]
        close(row["f1_post_drift"], mean(post), f"{m}/post")
        close(row["f1_post_drift_std"], stdev(post), f"{m}/post std")
    steps = data["per_step"]
    require(steps["steps"] == list(range(35, 50)) and steps["drift_step"] == 43
            and set(steps["models"]) == set(MODELS), "invalid per-step calendar")
    for m, vals in steps["models"].items():
        for field in ("f1_mean", "f1_std", "pr_auc_mean"):
            require(len(vals[field]) == 15 and all(math.isfinite(v) and 0 <= v <= 1 for v in vals[field]),
                    f"invalid aggregate curve: {m}/{field}")
        if current:
            require(len(vals["evaluated"]) == 15 and all(type(v) is bool for v in vals["evaluated"]),
                    "missing evaluated mask")
    reconstructed = {}
    for w, pool in pools.items():
        saved = data["h3"][w]
        rows = saved["per_seed"]
        require([r["seed"] for r in rows] == data["seeds"], "H3 paired seed mismatch")
        gaps = []
        for s, row in zip(seeds, rows, strict=True):
            g = mean(pool[m][s]["f1_illicit"] for m in MODELS if MODELS[m] == "gnn")
            tr = mean(pool[m][s]["f1_illicit"] for m in MODELS if MODELS[m] == "tree")
            close(row["gnn_mean_f1"], g, f"{w}/{s}/GNN")
            close(row["tree_mean_f1"], tr, f"{w}/{s}/tree")
            close(row["gap"], g-tr, f"{w}/{s}/gap")
            gaps.append(g-tr)
        mu = mean(gaps)
        half = t.ppf(.975, len(gaps)-1)*stdev(gaps)/math.sqrt(len(gaps))
        for name, value in (("gap_mean", mu), ("ci_low", mu-half), ("ci_high", mu+half)):
            close(saved[name], value, f"{w}/{name}")
        require(saved["n_seeds"] == len(gaps) and saved["rejected_h3"] == (mu-half > 0),
                "registered H3 decision mismatch")
        if current:
            require(saved["decision_valid"] is True and saved["decision_status"] == "eligible",
                    "registered graph not marked eligible")
        reconstructed[w] = {"gap_mean": mu, "ci_low": mu-half, "ci_high": mu+half,
                            "rejected_h3": bool(mu-half > 0)}
    require(data["h3"]["rejected"] == reconstructed["post_drift"]["rejected_h3"], "primary H3 mismatch")
    return {"scope": "registered aggregate arithmetic only; not independent label/model validation",
            "data": data["data"], "protocol": data["protocol"].get("version", "historical"),
            "receipt_verified": receipted, "models": len(MODELS), "seeds": len(seeds),
            "model_seed_runs": len(MODELS)*len(seeds), "known_support": supports,
            "leaderboard": [{"model": r["model"], "pooled_f1": r["f1_illicit"], "post_f1": r["f1_post_drift"]}
                            for r in board], "h3": reconstructed,
            "per_step_caveat": "per-step seed rows are not persisted; curve shape and range checked, not recomputed"}
