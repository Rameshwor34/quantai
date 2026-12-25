"""Generated warm-community interpolation versus cold transfer, not registered H3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

VERSION = "generated-community-transfer-v1"
SEEDS = (11, 37, 83, 127)
N_GROUPS = 12
HALF = 6
PER_GROUP = 12
MODES = ("local", "neighbor", "fixed_blend")


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",",":"), allow_nan=False).encode()).hexdigest()


def generate(seed):
    """All labels are fixed before any training partition; two matched regimes."""
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("invalid generated seed")
    rng = np.random.default_rng(seed)
    nodes = list(range(N_GROUPS*PER_GROUP))
    group = {i: i//PER_GROUP for i in nodes}
    clock = {i: 1 if i%PER_GROUP < HALF else 2 for i in nodes}
    u, v = rng.random(len(nodes)), rng.random(len(nodes))
    propensity = np.array([.85 if group[i]%2 == 0 else .15 for i in nodes])
    test = [i for i in nodes if clock[i] == 2 and group[i] < HALF]
    warm = [i for i in nodes if clock[i] == 1 and group[i] < HALF]
    cold = [i for i in nodes if clock[i] == 1 and group[i] >= HALF]
    stable = (u < propensity).astype(int)
    reversed_p = np.array([p if clock[i] == 1 else 1-p for i,p in enumerate(propensity)])
    shifted = (u < reversed_p).astype(int)
    labels = {"stable": stable.tolist(), "reversed": shifted.tolist()}
    # Fixed measurement mechanism P(signal=y)=.7 in both regimes, no fitting.
    local = {name: {i: .7 if (y[i] if v[i] < .7 else 1-y[i]) else .3 for i in test}
             for name, y in labels.items()}
    return {"nodes": nodes, "groups": group, "clock": clock, "test": test,
            "warm": warm, "cold": cold, "labels": labels, "local": local}


def topology(control=False):
    """Bipartite historical-to-test edges; cyclic placebo preserves every degree.

    Shift historical groups within each half by one, independently of generated
    labels. This intentionally changes community assignment, not a random graph null.
    """
    edges = []
    for g in range(N_GROUPS):
        h = (g//HALF)*HALF + ((g%HALF+int(control))%HALF)
        for a in range(h*PER_GROUP,h*PER_GROUP+HALF):
            for b in range(g*PER_GROUP+HALF,(g+1)*PER_GROUP):
                edges.append((a,b))
    return edges


def validate_topology(nodes, clock, edges):
    nodes = tuple(nodes)
    if (not 1 <= len(nodes) <= 400 or any(type(n) is not int for n in nodes)
            or len(set(nodes)) != len(nodes) or set(clock) != set(nodes)
            or any(type(c) is not int or c not in (1,2) for c in clock.values())):
        raise ValueError("invalid bounded node/clock mapping")
    neighbors = {i: [] for i in nodes}
    seen = set()
    for a,b in edges:
        if a not in neighbors or b not in neighbors or clock[a] != 1 or clock[b] != 2 or (a,b) in seen:
            raise ValueError("invalid duplicate or non-historical edge")
        seen.add((a,b))
        neighbors[a].append(b)
        neighbors[b].append(a)
    return {k: tuple(sorted(v)) for k,v in neighbors.items()}


def predict(nodes, clock, edges, historical_labels, local_scores, test_ids):
    """Pure evaluator accepts no complete label vector, only historical labels."""
    adjacency = validate_topology(nodes, clock, edges)
    test = tuple(test_ids)
    if (not historical_labels or any(k not in adjacency or clock[k] != 1 or v not in (0,1)
                                     for k,v in historical_labels.items())
            or not test or len(set(test)) != len(test)
            or any(k not in adjacency or clock[k] != 2 for k in test)
            or set(local_scores) != set(test)
            or any(not np.isfinite(p) or not 0 <= p <= 1 for p in local_scores.values())):
        raise ValueError("invalid historical labels/test local scores or hidden-label access")
    # Fixed beta(2,2) smoothing. Unavailable graph history falls back to neutral .5.
    out = {}
    for i in sorted(test):
        hist = [historical_labels[j] for j in adjacency[i] if j in historical_labels]
        neighbor = (2+sum(hist))/(4+len(hist))
        local = local_scores[i]
        out[i] = {"local": local, "neighbor": neighbor,
                  "fixed_blend": (local+neighbor)/2, "neighbor_support": len(hist)}
    return out


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p, dtype=float)
    if (y.ndim != 1 or y.shape != p.shape or not len(y) or not np.isin(y,[0,1]).all()
            or not np.isfinite(p).all() or np.any((p<0)|(p>1))):
        raise ValueError("invalid aligned metric inputs")
    # Grouped thresholds give tie-invariant step AP; undefined without positives.
    ap, positives, count = 0., 0, 0
    total = int(y.sum())
    for threshold in np.unique(p)[::-1]:
        at = p == threshold
        new = int(y[at].sum())
        positives += new
        count += int(at.sum())
        if total:
            ap += (new/total)*(positives/count)
    return {"n": len(y), "positive": total, "brier": float(np.mean((p-y)**2)),
            "average_precision": float(ap) if total else None}


def _evaluate(fixture, regime, training, edges):
    labels = fixture["labels"][regime]
    training_ids = fixture[training]
    test = fixture["test"]
    historical = {k: labels[k] for k in training_ids}
    p = predict(fixture["nodes"], fixture["clock"], edges, historical, fixture["local"][regime], test)
    # Only after predictions freeze, use generated test labels.
    y = [labels[k] for k in sorted(test)]
    aggregate = {mode: metrics(y,[p[k][mode] for k in sorted(test)]) for mode in MODES}
    groups = fixture["groups"]
    group_diff = []
    for g in sorted({groups[k] for k in test}):
        members = sorted(k for k in test if groups[k] == g)
        yy = [labels[k] for k in members]
        local = metrics(yy,[p[k]["local"] for k in members])
        blend = metrics(yy,[p[k]["fixed_blend"] for k in members])
        group_diff.append(blend["brier"]-local["brier"])
    return {"train_count": len(historical), "train_positive": sum(historical.values()),
            "test_count": len(test), "test_positive": sum(y),
            "mean_historical_neighbors": float(np.mean([row["neighbor_support"] for row in p.values()])),
            "no_historical_neighbor_count": sum(row["neighbor_support"]==0 for row in p.values()),
            "metrics": aggregate, "paired_blend_minus_local_brier": aggregate["fixed_blend"]["brier"]-aggregate["local"]["brier"],
            "component_paired_brier_summary": {"components": len(group_diff),
                                               "minimum": min(group_diff), "maximum": max(group_diff),
                                               "mean": float(np.mean(group_diff)), "improved_count": sum(x<0 for x in group_diff)},
            "test_set_sha256": _digest(sorted(test)),
            "training_set_sha256": _digest(sorted(training_ids))}


def run_generated_campaign():
    records = []
    e, c = topology(), topology(True)
    degree_parity = []
    for s in SEEDS:
        f = generate(s)
        a = validate_topology(f["nodes"], f["clock"], e)
        b = validate_topology(f["nodes"], f["clock"], c)
        parity = all(len(a[i]) == len(b[i]) for i in a)
        if not parity or len(f["warm"]) != len(f["cold"]) or set(f["warm"]) & set(f["cold"]):
            raise AssertionError("matched design failed")
        degree_parity.append(parity)
        conditions = {}
        for regime in ("stable","reversed"):
            for training in ("warm","cold"):
                for name, edges in (("aligned",e),("cyclic_placebo",c)):
                    conditions[f"{regime}/{training}/{name}"] = _evaluate(f,regime,training,edges)
        records.append({"seed":s, "generated_fixture_sha256":_digest(f),"conditions":conditions})
    summary = {}
    for key in records[0]["conditions"]:
        rows = [r["conditions"][key] for r in records]
        summary[key] = {
            "mean_blend_minus_local_brier": float(np.mean([r["paired_blend_minus_local_brier"] for r in rows])),
            "mean_historical_neighbors": float(np.mean([r["mean_historical_neighbors"] for r in rows])),
            "mean_local_brier": float(np.mean([r["metrics"]["local"]["brier"] for r in rows])),
            "mean_blend_brier": float(np.mean([r["metrics"]["fixed_blend"]["brier"] for r in rows])),
            "seed_improved_count": sum(r["paired_blend_minus_local_brier"]<0 for r in rows),
        }
    return {"protocol":VERSION, "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "config_sha256":_digest({"seeds":SEEDS,"groups":N_GROUPS,"per_group":PER_GROUP,"history_clock":1,
                                      "test_clock":2,"prior":[2,2],"signal_correct_probability":.7,
                                      "group_probabilities":[.15,.85],"topology":"within-half cyclic history permutation"}),
            "scope":"generated graph; no H3 data or externally validated transfer",
            "interpretation":"warm historical labels are allowed interpolation, not automatically leakage; cold components have no local labels",
            "caveat":"cyclic placebo is degree-preserving but not a statistical randomization null; fixed seed/component summaries are descriptive",
            "degree_parity_all_seeds":all(degree_parity), "records":records,"summary":summary}
