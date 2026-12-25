"""Compare independently pinned same-source synthetic replay evidence across runtimes.

Byte identity remains required for each individual file and its source inventory.
Only the explicit reduced numeric summaries are tolerance-compared. Discrete
support and design signatures are exact; a solver certificate is a bound, not
an assertion that different runtimes take identical numerical iterations.
"""
from __future__ import annotations

import math
from pathlib import Path

from quantai.research.evidence_bundle import _strict_json
from quantai.research.synthetic_annex import (
    MAX_ANNEX,
    canonical,
    require,
    sha,
    verify_annex,
)

TOLERANCES = {
    "conformal": {"absolute": 2e-12, "relative": 0.},
    "covariance": {"absolute": 1e-12, "relative": 2e-6},
    "graph": {"absolute": 2e-12, "relative": 0.},
    "selective": {"absolute": 2e-12, "relative": 0.},
}
SCOPE = "fixed synthetic same-source design/support and selected numeric summary comparison, not full output byte equivalence or independent empirical validation"


def _read_verified(repo, path, pin):
    checked = verify_annex(repo, path, pin)
    raw = Path(path).read_bytes()
    require(0 < len(raw) <= MAX_ANNEX and sha(raw) == pin, "annex changed after independent verification")
    return _strict_json(raw), checked


def discrete_design(w):
    """Extract explicitly selected design/support facts, not raw numeric observations."""
    con = w["conformal"]
    groups = {}
    for cell in con["cells"]:
        methods = {}
        for name, row in cell["methods"].items():
            def support(x):
                return (x["observations_descriptive"], x["finite_intervals_descriptive"])
            methods[name] = {
                "overall": support(row["overall"]),
                "groups": {g: support(v) for g, v in row["groups"].items()},
            }
        groups[cell["regime"]] = methods
    cov = w["covariance"]
    panels = {}
    for panel in cov["panels"]:
        source = panel["source"]
        rows = []
        for row in panel["rebalances"]:
            rows.append({
                "dates": [row[k] for k in ("train_start", "train_end", "heldout_start", "heldout_end")],
                "methods": {
                    key: {"rank": v["conditioning"]["numerical_rank"],
                          "singular": v["conditioning"]["singular_at_relative_tolerance"],
                          "heldout_observations": v["heldout"]["n"]}
                    for key, v in row["estimators"].items()},
            })
        panels[source["panel_id"]] = {"source": source, "windows": rows}
    graph = w["graph"]
    trial = {}
    for r in graph["records"]:
        v = r["result"]
        cells = {}
        for a, methods in v["evaluations"].items():
            cells[a] = {}
            for m, x in methods.items():
                cells[a][m] = {
                    "set_counts": [x[k] for k in ("n", "known_n", "unknown_n", "empty", "singleton", "both")],
                    "known_counts": [x["known_only"][k] for k in ("n", "covered", "singleton_n")],
                    "oracle_counts": [x["generated_latent_oracle"][k] for k in ("n", "covered", "singleton_n")],
                }
        trial[f'{r["seed"]}:{r["delay"]}:{r["regime"]}'] = {
            "support": v["support"], "cells": cells,
        }
    selective = w["selective"]
    choices = {}
    for row in selective["cells"]:
        policies = {}
        for p, methods in row["policies"].items():
            policies[p] = {
                m: {"accepted_total": v["overall"]["accepted_total_descriptive"],
                    "group_counts": {g: x["accepted_total_descriptive"] for g, x in v["subgroups"].items()}}
                for m, v in methods.items()}
        choices[row["regime"]] = {"threshold_counts": row["risk_threshold_counts"], "policies": policies}
    return {
        "conformal": {"config": con["config"], "support": groups},
        "covariance": {"protocol": cov["protocol"], "panels": panels},
        "graph": {"seeds": graph["seeds"], "regimes": graph["regimes"], "delays": graph["delays"],
                  "alphas": graph["alphas"], "clocks": graph["clocks"], "trials": trial,
                  "finite_rank": graph["finite_rank_witness"], "frozen_pairs": graph["frozen_pair_checks"]},
        "selective": {"config": selective["config"], "choices": choices},
    }


def compare_summary(reference, candidate):
    require(set(reference) == set(candidate) == set(TOLERANCES), "summary family inventory differs")
    result = {}
    for family in TOLERANCES:
        policy = TOLERANCES[family]
        stats = {"numeric_floats": 0, "exact_discrete": 0, "bound_only": 0,
                 "max_absolute_difference": 0., "max_relative_difference_nonzero": 0.}

        def walk(a, b, path, stats, policy):
            if isinstance(a, dict):
                require(isinstance(b, dict) and set(a) == set(b), f"summary keys differ: {path}")
                for k in sorted(a):
                    walk(a[k], b[k], path + "/" + k, stats, policy)
            elif path == "covariance/max_scaled_gap":
                require(type(a) in (float, int) and type(b) in (float, int)
                        and -1e-10 <= a <= 1e-7 and -1e-10 <= b <= 1e-7,
                        "independent covariance certificate exceeded fixed bound")
                stats["bound_only"] += 1
            elif isinstance(a, float):
                require(type(b) is float and math.isfinite(a) and math.isfinite(b), f"nonfinite or type mismatch: {path}")
                require(math.isclose(a, b, abs_tol=policy["absolute"], rel_tol=policy["relative"]),
                        f"numeric summary exceeds preregistered replay tolerance: {path}")
                diff = abs(a - b)
                scale = max(abs(a), abs(b))
                stats["numeric_floats"] += 1
                stats["max_absolute_difference"] = max(stats["max_absolute_difference"], diff)
                if scale > 0:
                    stats["max_relative_difference_nonzero"] = max(stats["max_relative_difference_nonzero"], diff / scale)
            else:
                require(type(a) is type(b) and a == b, f"discrete summary differs: {path}")
                stats["exact_discrete"] += 1

        walk(reference[family], candidate[family], family, stats, policy)
        result[family] = stats
    return result


def compare_annexes(repo, reference, candidate, *, reference_sha256, candidate_sha256):
    a, av = _read_verified(repo, reference, reference_sha256)
    b, bv = _read_verified(repo, candidate, candidate_sha256)
    require(av["revision"] == bv["revision"] and a["source_inventory"] == b["source_inventory"],
            "replay source/input inventory differs")
    ad, bd = discrete_design(a["witnesses"]), discrete_design(b["witnesses"])
    signatures = {k: sha(canonical(v)) for k, v in ad.items()}
    expected = {k: sha(canonical(v)) for k, v in bd.items()}
    require(signatures == expected, "predeclared exact discrete design or support differs")
    stats = compare_summary(a["summary"], b["summary"])
    body = {"schema": "quantai-synthetic-replay-comparison-v1", "revision": av["revision"],
            "reference_sha256": av["sha256"], "candidate_sha256": bv["sha256"],
            "source_inventory_sha256": a["source_inventory_sha256"],
            "reference_runtime": a["runtime"], "candidate_runtime": b["runtime"],
            "individual_file_byte_identity": av["sha256"] == bv["sha256"],
            "exact_discrete_design_sha256": signatures, "tolerance_policy": TOLERANCES,
            "summary_comparison": stats, "scope": SCOPE, "matched": True,
            "limitations": "Solver scaled gap is checked against fixed 1e-7 bound independently; fit and receipt hashes, floating point intermediate values, per-trial optimization iterations and other full payload fields are not asserted equivalent."}
    return body | {"content_sha256": sha(canonical(body))}
