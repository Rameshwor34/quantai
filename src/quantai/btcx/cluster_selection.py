"""Finite generated graph-cluster label reveal designs, not real AML inference."""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

VERSION = "generated-cluster-selection-v1"
FLOOR = 1e-6
METRICS = ("prevalence", "brier_a", "paired_brier_a_minus_b")


def components(ids, edges):
    """Deterministic undirected components aligned with input node order."""
    ids = tuple(ids)
    if not 1 <= len(ids) <= 400 or any(type(x) is not int for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("bounded unique integer nodes required")
    parent = {x: x for x in ids}
    seen = set()

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        if type(a) is not int or type(b) is not int or a not in parent or b not in parent or a == b:
            raise ValueError("invalid edge")
        key = tuple(sorted((a, b)))
        if key in seen:
            raise ValueError("duplicate undirected edge")
        seen.add(key)
        ra, rb = find(a), find(b)
        parent[max(ra, rb)] = min(ra, rb)
    roots = [find(x) for x in ids]
    mapping = {r: i for i, r in enumerate(sorted(set(roots)))}
    return np.array([mapping[r] for r in roots], dtype=int)


def inclusion(groups, cluster_pi, node_pi):
    """Independent component reveal followed by independent conditional node reveal."""
    g = np.asarray(groups)
    q = np.asarray(cluster_pi, dtype=float)
    r = np.asarray(node_pi, dtype=float)
    if (g.ndim != 1 or not 1 <= len(g) <= 400 or g.dtype.kind not in "iu"
            or q.ndim != 1 or r.shape != g.shape
            or not np.array_equal(np.unique(g), np.arange(len(q)))):
        raise ValueError("aligned contiguous group indices and probabilities required")
    for p in (q, r):
        if not np.isfinite(p).all() or np.any((p < FLOOR) | (p > 1)):
            raise ValueError("probabilities violate positive design floor or unit interval")
    pi = q[g] * r
    same = g[:, None] == g[None, :]
    joint = np.where(same, q[g][:, None] * np.outer(r, r), np.outer(pi, pi))
    np.fill_diagonal(joint, pi)
    if np.any(joint < FLOOR):
        raise ValueError("joint inclusion violates positive design floor")
    return pi, joint


def additive_losses(labels, scores_a, scores_b):
    y, a, b = map(np.asarray, (labels, scores_a, scores_b))
    if y.ndim != 1 or not len(y) or a.shape != y.shape or b.shape != y.shape or not np.isin(y, [0, 1]).all():
        raise ValueError("aligned binary labels and scores required")
    if any(not np.isfinite(x).all() or np.any((x < 0) | (x > 1)) for x in (a, b)):
        raise ValueError("scores must be finite probabilities")
    return np.column_stack((y, (a-y)**2, (a-y)**2-(b-y)**2))


def _design_arrays(z, pi, joint):
    z, pi, joint = map(lambda x: np.asarray(x, dtype=float), (z, pi, joint))
    n = len(pi) if pi.ndim == 1 else 0
    if not 1 <= n <= 400 or z.ndim != 2 or z.shape[0] != n or not 1 <= z.shape[1] <= 10 or joint.shape != (n, n):
        raise ValueError("invalid design dimensions")
    if not all(np.isfinite(x).all() for x in (z, pi, joint)) or np.max(np.abs(z)) > 1:
        raise ValueError("finite bounded additive values required")
    if (np.any(pi < FLOOR) or np.any(pi > 1) or np.any(joint < FLOOR)
            or not np.allclose(joint, joint.T, rtol=0, atol=1e-12)
            or not np.allclose(np.diag(joint), pi, rtol=0, atol=1e-12)
            or np.any(joint > np.minimum.outer(pi, pi)+1e-12)
            or np.any(joint < np.maximum(0, pi[:, None]+pi[None, :]-1)-1e-12)):
        raise ValueError("infeasible marginal/joint inclusions")
    return z, pi, joint


def design_truth(z, pi, joint):
    """Exact covariance-sum variance conditional on a fixed finite population."""
    z, pi, joint = _design_arrays(z, pi, joint)
    scaled = z / pi[:, None] / len(pi)
    delta = joint - np.outer(pi, pi)
    var = np.einsum("im,ij,jm->m", scaled, delta, scaled)
    if np.any(var < -1e-10):
        raise ValueError("negative design variance: invalid covariance")
    iid = np.sum(scaled**2 * (pi*(1-pi))[:, None], axis=0)
    return z.mean(axis=0), np.maximum(0, var), iid


def sample_estimate(observed_z, pi, joint, mask):
    """Design-unbiased HT mean and joint-inclusion variance estimate.

    Only included node values are used; signed variance estimates may be negative.
    """
    mask = np.asarray(mask)
    pi = np.asarray(pi, dtype=float)
    if mask.dtype.kind != "b" or mask.shape != pi.shape:
        raise ValueError("aligned boolean sample mask required")
    obs = np.asarray(observed_z, dtype=float)
    if obs.ndim != 2 or len(obs) != int(mask.sum()):
        raise ValueError("provide only selected additive values in node order")
    full = np.zeros((len(pi), obs.shape[1]))
    full[mask] = obs
    z, pi, joint = _design_arrays(full, pi, joint)
    scaled = z[mask]/pi[mask, None]/len(pi)
    p = pi[mask]
    j = joint[np.ix_(mask, mask)]
    delta = j - np.outer(p, p)
    v = np.einsum("im,ij,jm->m", scaled, delta/j, scaled)
    return scaled.sum(axis=0), v


def mask_probability(mask, groups, cluster_pi, node_pi):
    g = np.asarray(groups)
    q, r = np.asarray(cluster_pi), np.asarray(node_pi)
    inclusion(g, q, r)
    mask = np.asarray(mask)
    if mask.shape != g.shape or mask.dtype.kind != "b":
        raise ValueError("aligned boolean mask required")
    result = 1.
    for c in range(len(q)):
        m, p = mask[g == c], r[g == c]
        conditional = np.prod(np.where(m, p, 1-p))
        result *= q[c]*conditional + (1-q[c] if not m.any() else 0)
    return float(result)


def exact_witness():
    groups = components([30, 7, 5, 9, 1, 4, 12], [(30, 7), (5, 9), (4, 12)])
    q = [.6, .45, .7, .8]
    r = [.5, .8, .6, .9, .7, .5, .9]
    z = additive_losses([1, 1, 0, 0, 1, 0, 1],
                        [.9, .8, .1, .4, .3, .2, .1],
                        [.2, .3, .4, .1, .6, .6, .9])
    pi, joint = inclusion(groups, q, r)
    truth, variance, iid = design_truth(z, pi, joint)
    mass, first, second = 0., np.zeros(len(pi)), np.zeros_like(joint)
    mean, mean_sq, v_mean = np.zeros(3), np.zeros(3), np.zeros(3)
    negative_prob = np.zeros(3)
    for bits in itertools.product((False, True), repeat=len(pi)):
        mask = np.array(bits)
        prob = mask_probability(mask, groups, q, r)
        estimate, v = sample_estimate(z[mask], pi, joint, mask)
        mass += prob
        first += prob*mask
        second += prob*np.outer(mask, mask)
        mean += prob*estimate
        mean_sq += prob*estimate**2
        v_mean += prob*v
        negative_prob += prob*(v < -1e-12)
    checks = {
        "probability_mass": abs(mass-1),
        "first_inclusion": float(np.max(np.abs(first-pi))),
        "joint_inclusion": float(np.max(np.abs(second-joint))),
        "ht_expectation": float(np.max(np.abs(mean-truth))),
        "ht_variance": float(np.max(np.abs(mean_sq-mean**2-variance))),
        "variance_estimator_expectation": float(np.max(np.abs(v_mean-variance))),
    }
    if max(checks.values()) > 1e-10:
        raise AssertionError("exact design witness failed")
    return {"masks": 2**len(pi), "absolute_errors": checks,
            "truth": truth.tolist(), "exact_variance": variance.tolist(),
            "iid_variance": iid.tolist(), "expected_variance_estimator": v_mean.tolist(),
            "negative_estimate_probability": negative_prob.tolist()}


def _repeat(z, groups, q, r, draws, seed):
    pi, joint = inclusion(groups, q, r)
    truth, var, iid = design_truth(z, pi, joint)
    rng = np.random.default_rng(seed)
    values, estimates, support = [], [], []
    for _ in range(draws):
        mask = (rng.random(len(q)) < q)[groups] & (rng.random(len(r)) < r)
        a, v = sample_estimate(z[mask], pi, joint, mask)
        values.append(a)
        estimates.append(v)
        support.append(int(mask.sum()))
    a, v = np.array(values), np.array(estimates)
    return {"truth": truth.tolist(), "mean_ht": a.mean(axis=0).tolist(),
            "exact_variance": var.tolist(), "iid_variance": iid.tolist(),
            "variance_ratio_to_iid": (var/iid).tolist(),
            "empirical_variance": a.var(axis=0, ddof=1).tolist(),
            "mean_estimated_variance": v.mean(axis=0).tolist(),
            "negative_estimate_fraction": (v < -1e-12).mean(axis=0).tolist(),
            "oracle_normal_interval_coverage": (np.abs(a-truth) <= 1.96*np.sqrt(var)).mean(axis=0).tolist(),
            "naive_iid_normal_interval_coverage": (np.abs(a-truth) <= 1.96*np.sqrt(iid)).mean(axis=0).tolist(),
            "mean_selected": float(np.mean(support)), "empty_fraction": float(np.mean(np.array(support)==0))}


def run_generated_campaign(draws=300):
    if type(draws) is not int or not 20 <= draws <= 2000:
        raise ValueError("draws outside bounded study range")
    ids = list(range(48))
    groups = components(ids, [(i, i+1) for i in range(47) if (i+1)%6])
    y = (groups % 3 == 0).astype(int)
    a = np.where(y, .25, .3)
    b = np.where(y, .75, .5)
    z = additive_losses(y, a, b)
    configs = {"independent": (np.ones(8), np.full(48, .3)),
               "clustered": (np.full(8, .4), np.full(48, .75))}
    result = {name: [_repeat(z, groups, q, r, draws, s) for s in (31, 79, 127)]
              for name, (q, r) in configs.items()}
    fixture = {"groups": groups.tolist(), "losses": z.tolist(),
               "designs": {k:[q.tolist(),r.tolist()] for k,(q,r) in configs.items()},
               "draws": draws, "seeds": [31,79,127]}
    digest = hashlib.sha256(json.dumps(fixture, sort_keys=True, separators=(",",":")).encode()).hexdigest()
    return {"protocol": VERSION, "metric_order": list(METRICS), "draws_per_seed": draws,
            "fixture_config_sha256": digest, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope": "generated finite population; known design only; no real label mechanism or operational inference",
            "interval_caveat": "normal approximations use oracle variance; finite-design coverage not guaranteed",
            "exact": exact_witness(), "repeated": result}
