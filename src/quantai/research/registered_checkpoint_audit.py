"""Independent arithmetic audit of aggregate-only registered BTC-X recovery checkpoints."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t

from quantai.research.evidence_bundle import _strict_json
from quantai.research.graph_aggregate_audit import MODELS, require, validate_metric
from quantai.research.replay import sha256_file

GRID = [f"{m}:{s}" for m in MODELS for s in range(5)]
SOURCE_FILES = ("data.py", "models.py", "protocol.py", "diagnostics.py", "exploratory.py", "registered_resume.py")


def audit_registered_checkpoint(path: Path, *, frozen_repo: Path | None = None,
                                data_dir: Path | None = None, expected_sha256: str | None = None) -> dict:
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 16*1024*1024,
            "invalid aggregate checkpoint")
    blob = path.read_bytes()
    require(0 < len(blob) <= 16*1024*1024, "checkpoint exceeds resource bound")
    digest = hashlib.sha256(blob).hexdigest()
    require(expected_sha256 is None or digest == expected_sha256, "independent checkpoint digest mismatch")
    envelope = _strict_json(blob)
    require(set(envelope) == {"payload", "sha256"}, "invalid checkpoint envelope")
    payload = envelope["payload"]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    require(hashlib.sha256(canonical).hexdigest() == envelope["sha256"], "checkpoint payload digest mismatch")
    require(set(payload) == {"manifest", "records"}, "invalid checkpoint payload")
    manifest, records = payload["manifest"], payload["records"]
    require(manifest["version"] == "registered-resume-v1" and manifest["pair_grid"] == GRID
            and manifest["threshold"] == .5 and manifest["train_kwargs"] == {}
            and set(records) <= set(GRID), "registered grid/config mismatch")
    p = manifest["protocol"]
    require(p["version"] == "causal-graph-v2" and p["models"] == list(MODELS)
            and p["train_steps"] == [1,34] and p["test_steps"] == [35,49]
            and p["drift_step"] == 43 and p["default_seeds"] == list(range(5)),
            "registered protocol mismatch")
    graph = manifest["graph_summary"]
    name = graph["name"]
    full_shape = (name in {"elliptic", "synthetic_elliptic_v1"} and graph["n_nodes"] == 203769
                  and graph["n_edges"] == 234355 and graph["n_steps"] == 49
                  and graph["n_features"] == (165 if name == "elliptic" else 23))
    source_match = None
    if frozen_repo is not None:
        root = frozen_repo / "src/quantai/btcx"
        h = hashlib.sha256()
        for f in [*(root / p for p in SOURCE_FILES), root.parent/"validate/bootstrap.py"]:
            h.update(f.name.encode())
            h.update(f.read_bytes())
        source_match = h.hexdigest() == manifest["implementation"]["source_sha256"]
        require(source_match, "frozen implementation fingerprint mismatch")
    inputs_match = None
    files = manifest["input_files"]
    input_names = {"elliptic_nodes.parquet", "elliptic_edges.parquet"}
    require(len(files) == 2 and {f["name"] for f in files} == input_names
            and all(type(f["bytes"]) is int and f["bytes"] > 0 and re.fullmatch(r"[0-9a-f]{64}", f["sha256"]) is not None for f in files),
            "registered input identity incomplete")
    if data_dir is not None:
        require(name in {"elliptic","synthetic_elliptic_v1"}, "unrecognized input profile")
        base = data_dir / ("raw/elliptic/parquet" if name == "elliptic" else "processed/elliptic_synthetic")
        inputs_match = all((base/f["name"]).stat().st_size == f["bytes"]
                           and sha256_file(base/f["name"]) == f["sha256"] for f in files)
        require(inputs_match, "checkpoint input bytes differ")
    support = manifest["known_class_support"]
    require(set(support["per_step"]) == {str(i) for i in range(35,50)}, "registered support clock missing")
    for field in ("n","n_illicit"):
        for w, steps in (("pre_drift", range(35,43)), ("post_drift", range(43,50)), ("pooled", range(35,50))):
            require(support[w][field] == sum(support["per_step"][str(s)][field] for s in steps),
                    "support counts fail per-step identity")
    for key, record in records.items():
        for w in ("pooled","pre_drift","post_drift"):
            if support[w]["n"]:
                n,p = validate_metric(record[w], f"{key}/{w}")
                require((n,p)==(support[w]["n"],support[w]["n_illicit"]), "checkpoint support mismatch")
        expected = {s for s,c in support["per_step"].items() if c["n"]}
        require(set(record["per_step"]) == expected, "per-step metric clock mismatch")
        for s,m in record["per_step"].items():
            n,p = validate_metric(m, f"{key}/{s}")
            require((n,p)==(support["per_step"][s]["n"],support["per_step"][s]["n_illicit"]),
                    "per-step class support mismatch")
    result = {"scope":"independent checkpoint aggregate arithmetic; not raw-label/model verification",
              "checkpoint_sha256":digest,"payload_sha256":envelope["sha256"],
              "completed_pairs":len(records),"planned_pairs":len(GRID),
              "source_match":source_match,"input_bytes_match":inputs_match,
              "complete":set(records)==set(GRID),"decision_valid":False,"h3":None,"leaderboard":None}
    if not result["complete"]:
        return result
    both = all(0 < support[w]["n_illicit"] < support[w]["n"] for w in ("train","pooled","pre_drift","post_drift"))
    eligible = bool(full_shape and manifest["full_shape_and_file_identity"] and both
                    and source_match is True and inputs_match is True)
    scores = []
    for m in MODELS:
        rows = [records[f"{m}:{s}"] for s in range(5)]
        scores.append({"model":m,"pooled_f1":mean(r["pooled"]["f1_illicit"] for r in rows),
                       "post_f1":mean(r["post_drift"]["f1_illicit"] for r in rows)})
    scores.sort(key=lambda x:-x["pooled_f1"])
    intervals = {}
    for w in ("pooled","post_drift"):
        gaps = []
        for s in range(5):
            g = mean(records[f"{m}:{s}"][w]["f1_illicit"] for m in MODELS if MODELS[m]=="gnn")
            tr = mean(records[f"{m}:{s}"][w]["f1_illicit"] for m in MODELS if MODELS[m]=="tree")
            gaps.append(g-tr)
        mu = mean(gaps)
        half = t.ppf(.975,4)*stdev(gaps)/math.sqrt(5)
        intervals[w] = {"gap_mean":mu,"ci_low":mu-half,"ci_high":mu+half,"rejected_h3":bool(eligible and mu-half>0)}
    result.update(decision_valid=eligible,h3=intervals,leaderboard=scores)
    return result
