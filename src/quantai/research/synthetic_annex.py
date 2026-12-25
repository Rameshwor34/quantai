"""Exact-Git replay and independently reconciled public synthetic witness annex.

Only four fixed synthetic studies run from extracted committed source and three
already-public synthetic panels. No local market/transaction data are read.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path

from quantai.research.evidence_bundle import FINGERPRINT, _strict_json
from quantai.research.release_preflight import _batch_blobs, inspect_tree

PIN = "421b261aa935204d34f65821219171085def2ae9"
SCRIPTS = {
    "conformal": "scripts/run_conformal_shift.py",
    "covariance": "scripts/audit_covariance_stability.py",
    "graph": "scripts/audit_btcx_as_issued_conformal.py",
    "selective": "scripts/run_selective_abstention.py",
}
PANELS = ("crypto_majors", "equity_sectors", "multi_asset")
PANEL_ROOT = "apps/web/public/data/returns/"
MAX_OUTPUT = 1024 * 1024
MAX_ANNEX = 4 * 1024 * 1024
SCOPE = "fixed public synthetic aggregate witnesses; not empirical market, operational or registered holdout evidence"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b, *, absolute=1e-10):
    return type(a) in (int, float) and type(b) in (int, float) and math.isclose(
        a, b, rel_tol=1e-9, abs_tol=absolute)


def probability(v):
    return type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1


def fixed_blobs(repo, revision):
    require(revision == PIN, "annex only admits the fixed published M800 revision")
    tree = inspect_tree(repo, revision)
    selected = {p: row for p, row in tree.items() if p.startswith("src/quantai/")}
    names = {*SCRIPTS.values(), *(PANEL_ROOT + p + ".json" for p in PANELS), "requirements.lock"}
    require(names <= tree.keys() and len(selected) > 100, "pinned source or panels missing")
    selected.update({p: tree[p] for p in names})
    return _batch_blobs(repo, selected)


def inventory(blobs):
    return {p: {"bytes": len(b), "sha256": sha(b)} for p, b in sorted(blobs.items())}


def check_self(receipt):
    require(receipt.get("receipt_sha256") == sha(canonical(
        {k: v for k, v in receipt.items() if k != "receipt_sha256"})), "synthetic receipt digest differs")


def conformal_summary(receipt, files):
    check_self(receipt)
    require(receipt["schema"] == "synthetic_conformal_shift_v1"
            and receipt["source_sha256"] == files["src/quantai/validate/conformal_shift.py"]["sha256"],
            "conformal source identity differs")
    cfg = receipt["config"]
    regimes = ["stationary", "covariate_shift", "concept_shift", "temporal_dependence"]
    methods = {"absolute_split", "known_scale_normalized", "mondrian_group", "known_ratio_weighted"}
    require(cfg["n_test"] == 512 and cfg["n_calibration"] == 128 and cfg["replicates"] == 32
            and cfg["alpha"] == .1 and [r["regime"] for r in receipt["cells"]] == regimes,
            "conformal design differs")
    out = {}
    for cell in receipt["cells"]:
        require(set(cell["methods"]) == methods, "conformal methods differ")
        out[cell["regime"]] = {}
        for method, row in cell["methods"].items():
            o = row["overall"]
            require(set(row["groups"]) == {"0", "1"}, "conformal groups differ")
            group = list(row["groups"].values())
            total, finite = o["observations_descriptive"], o["finite_intervals_descriptive"]
            require(total == 32 * 512 and type(finite) is int and 0 <= finite <= total
                    and sum(g["observations_descriptive"] for g in group) == total
                    and sum(g["finite_intervals_descriptive"] for g in group) == finite
                    and close(o["infinite_rate"]["mean"], 1 - finite / total),
                    "conformal support or infinite interval accounting differs")
            for field in ("empirical_coverage", "expected_predictor_conditional_coverage", "infinite_rate"):
                require(probability(o[field]["mean"]), "invalid conformal mean")
            out[cell["regime"]][method] = {
                "coverage": o["empirical_coverage"]["mean"],
                "infinite_rate": o["infinite_rate"]["mean"],
                "expected_coverage": o["expected_predictor_conditional_coverage"]["mean"],
            }
    return out


def covariance_summary(receipt, files):
    check_self(receipt)
    methods = {"sample_ddof1", "ledoit_wolf", "diagonal", "eigenfloor"}
    require(receipt["protocol"]["lookback"] == 120 and receipt["protocol"]["rebalance_every"] == 30
            and receipt["protocol"]["bounds"] == [0., .4] and len(receipt["panels"]) == 3,
            "covariance design differs")
    maximum = 0.
    count = 0
    means = {}
    for panel in receipt["panels"]:
        pid = panel["source"]["panel_id"]
        require(pid in PANELS and pid not in means
                and panel["source"]["sha256"] == files[PANEL_ROOT + pid + ".json"]["sha256"]
                and len(panel["rebalances"]) == 4, "covariance source or window differs")
        result = {m: [] for m in methods}
        for row in panel["rebalances"]:
            require(row["train_start"] <= row["train_end"] < row["heldout_start"] <= row["heldout_end"]
                    and set(row["estimators"]) == methods, "covariance calendar or methods differ")
            for method, r in row["estimators"].items():
                w, cert, attr, held = (r[k] for k in ("weights", "certificate", "attribution", "heldout"))
                gap, var = cert["scaled_gap"], cert["variance"]
                require(set(w) == set(panel["source"]["assets"]) and all(
                    type(x) in (int, float) and 0 <= x <= .4 + 1e-8 for x in w.values())
                    and close(sum(w.values()), 1.) and -1e-10 <= gap <= 1e-7
                    and close(cert["supporting_plane_lower_bound"] + cert["absolute_gap"], var)
                    and close(var, attr["variance"]) and close(var, held["forecast_variance"])
                    and close(sum(attr["asset_variance_contributions"].values()), var)
                    and close(sum(g["variance_contribution"] for g in attr["spectral_groups"]), var)
                    and held["n"] == 30 and held["heldout_sample_variance"] >= 0,
                    "covariance certificate or reconciliation differs")
                maximum = max(maximum, gap)
                count += 1
                result[method].append(held["heldout_sample_variance"])
        means[pid] = {m: sum(result[m]) / 4 for m in sorted(methods)}
    require(set(means) == set(PANELS) and count == 48, "covariance witnesses incomplete")
    return {"certified_targets": count, "max_scaled_gap": maximum, "mean_heldout_variance": means}


def graph_summary(receipt, files):
    require(receipt["version"] == "generated-as-issued-conformal-v1"
            and receipt["source_sha256"] == files["src/quantai/btcx/as_issued_conformal.py"]["sha256"]
            and receipt["decision_valid"] is False and receipt["planned_trials"] == receipt["completed_trials"] == 12,
            "graph design or source differs")
    regimes = ("stable", "shifted")
    delays = ("short_independent", "positive_delayed")
    expected = {(s, d, r) for s in range(3) for d in delays for r in regimes}
    rows = {}
    for record in receipt["records"]:
        key = (record["seed"], record["delay"], record["regime"])
        require(key in expected and key not in rows and record["status"] == "complete", "graph trials differ")
        data = record["result"]
        rows[key] = data
        require(data["decision_valid"] is False, "unexpected graph decision claim")
        for alpha in ("0.1", "0.2"):
            for method in ("marginal", "class_conditional"):
                v = data["evaluations"][alpha][method]
                n, k = v["n"], v["known_n"]
                oracle, known = v["generated_latent_oracle"], v["known_only"]
                lo, hi = v["population_coverage_unknown_assignment_bounds"]
                require(type(n) is int and n > 0 and n == k + v["unknown_n"]
                        and n == v["empty"] + v["singleton"] + v["both"]
                        and oracle["n"] == n and known["n"] == k
                        and close(oracle["coverage"], oracle["covered"] / n)
                        and (known["coverage"] is None if k == 0 else close(known["coverage"], known["covered"] / k))
                        and close(v["singleton_rate"], v["singleton"] / n)
                        and probability(lo) and probability(hi) and lo <= oracle["coverage"] <= hi
                        and close(v["abstention_rate"], 1 - v["singleton_rate"]),
                        "graph coverage or support differs")
            q = data["thresholds"][alpha]
            for value in (q["marginal"], *q["class_conditional"].values()):
                require(value["rank"] == math.ceil((value["n"] + 1) * (1 - Fraction(alpha)))
                        and probability(value["threshold"]), "graph finite rank differs")
    require(set(rows) == expected and len(receipt["frozen_pair_checks"]) == 6, "missing graph trials")
    for s in range(3):
        for d in delays:
            a, b = (rows[(s, d, r)] for r in regimes)
            require(all(a[k] == b[k] for k in ("fit_sha256", "calibration_sha256")), "graph frozen pair differs")
    require(receipt["finite_rank_witness"] == {
        "0.1": {"rotations": 5, "covered": 5, "coverage": 1.},
        "0.2": {"rotations": 5, "covered": 4, "coverage": .8}}, "finite rank rotation differs")
    comparisons = {}
    for r in regimes:
        for d in delays:
            for m in ("marginal", "class_conditional"):
                for a in ("0.1", "0.2"):
                    v = [rows[(s, d, r)]["evaluations"][a][m] for s in range(3)]
                    key = f"{r}:{d}:{m}:{a}"
                    value = sum(x["generated_latent_oracle"]["coverage"] for x in v) / 3
                    require(close(value, receipt["sensitivity"][key]["oracle_coverage_mean"]),
                            "graph aggregate coverage differs")
                    comparisons[key] = value
    return {"trials": len(rows), "frozen_pairs": 6, "oracle_coverage": comparisons}


def selective_summary(receipt, files):
    check_self(receipt)
    source = {n: files["src/quantai/validate/" + n]["sha256"] for n in
              ("selective_abstention.py", "robustness.py")}
    require(receipt["schema"] == "synthetic_selective_abstention_v1"
            and receipt["source_sha256"] == sha(canonical(source)), "selective source differs")
    regimes = ("stationary", "covariate_shift", "concept_ranking_shift")
    cfg = receipt["config"]
    require(cfg["replicates"] == 32 and cfg["n_test"] == 1024 and cfg["n_calibration"] == 512
            and [c["regime"] for c in receipt["cells"]] == list(regimes), "selective design differs")
    out = {}
    for cell in receipt["cells"]:
        policies = cell["policies"]
        require(set(policies) == {"risk_calibration_control", "coverage_25", "coverage_50", "coverage_75"},
                "selective policy inventory differs")
        for row in policies.values():
            counts = []
            require(set(row) == {"confidence", "random_matched_count", "oracle_matched_count"},
                    "selective comparator inventory differs")
            for method in row.values():
                o = method["overall"]
                count = o["accepted_total_descriptive"]
                counts.append(count)
                require(type(count) is int and close(o["coverage"]["mean"], count / (32 * 1024))
                        and sum(g["accepted_total_descriptive"] for g in method["subgroups"].values()) == count
                        and 0 <= o["max_expected_loss_identity_error"] <= 1e-10,
                        "selective coverage, subgroup or risk identity differs")
            require(len(set(counts)) == 1, "selective same-count comparators differ")
        o = policies["risk_calibration_control"]["confidence"]["overall"]
        out[cell["regime"]] = {"coverage": o["coverage"]["mean"],
                               "known_risk": o["known_expected_accepted_risk"]["mean"]}
    return out


def reconcile(witnesses, files):
    require(set(witnesses) == set(SCRIPTS), "synthetic witness inventory differs")
    return {
        "conformal": conformal_summary(witnesses["conformal"], files),
        "covariance": covariance_summary(witnesses["covariance"], files),
        "graph": graph_summary(witnesses["graph"], files),
        "selective": selective_summary(witnesses["selective"], files),
    }


def build_annex(repo, revision=PIN):
    blobs = fixed_blobs(repo, revision)
    files = inventory(blobs)
    output = {}
    with tempfile.TemporaryDirectory(prefix="quantai-synthetic-annex-") as directory:
        root = Path(directory)
        for name, data in blobs.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        env = os.environ.copy()
        env.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", QUANTAI_DATA_DIR=str(root / "no-local-data"))
        for name, script in SCRIPTS.items():
            run = subprocess.run([sys.executable, "-I", "-B", script], cwd=root, env=env,
                                 capture_output=True, timeout=240, check=True)
            require(0 < len(run.stdout) <= MAX_OUTPUT, "synthetic witness output size differs")
            output[name] = _strict_json(run.stdout)
    summary = reconcile(output, files)
    body = {"schema": "quantai-public-synthetic-annex-v1", "revision": revision,
            "scope": SCOPE, "source_inventory": files, "source_inventory_sha256": sha(canonical(files)),
            "runtime": {"python": platform.python_version(), "platform": sys.platform,
                        **{p: version(p) for p in ("numpy", "scipy", "pandas", "scikit-learn")}},
            "witnesses": output, "summary": summary,
            "note": "same-environment replay; cross-runtime numerical bytes may differ; no raw observations or event-score arrays"}
    return body | {"content_sha256": sha(canonical(body))}


def verify_annex(repo, path, expected_sha256):
    path = Path(path)
    require(isinstance(expected_sha256, str) and FINGERPRINT.fullmatch(expected_sha256)
            and path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_ANNEX,
            "invalid annex or independent pin")
    raw = path.read_bytes()
    require(0 < len(raw) <= MAX_ANNEX and sha(raw) == expected_sha256, "annex independent hash differs")
    value = _strict_json(raw)
    claim = value.pop("content_sha256")
    require(set(value) == {"schema", "revision", "scope", "source_inventory", "source_inventory_sha256",
                           "runtime", "witnesses", "summary", "note"}
            and value["schema"] == "quantai-public-synthetic-annex-v1" and value["scope"] == SCOPE
            and sha(canonical(value)) == claim, "annex identity or content hash differs")
    files = inventory(fixed_blobs(repo, value["revision"]))
    require(value["source_inventory"] == files and value["source_inventory_sha256"] == sha(canonical(files)),
            "annex exact source inventory differs")
    require(reconcile(value["witnesses"], files) == value["summary"], "annex independently reduced summary differs")
    return {"verified": True, "revision": value["revision"], "sha256": expected_sha256,
            "bytes": len(raw), "source_files": len(files), "witnesses": sorted(value["witnesses"]),
            "graph_trials": value["summary"]["graph"]["trials"],
            "covariance_targets": value["summary"]["covariance"]["certified_targets"], "scope": SCOPE}
