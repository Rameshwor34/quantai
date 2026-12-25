"""Bounded repeated-sampling calibration diagnostics on known synthetic truth.

This is an exploratory Monte Carlo audit, not a registered test, actual
market inference, proof of exact calibration, or a basis to select a
favourable method after inspecting the grid.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import norm, t

from quantai.validate.bootstrap import circular_block_index_matrix
from quantai.validate.dm import diebold_mariano
from quantai.validate.robustness import holm_adjust, monte_carlo_tail_interval
from quantai.validate.spa import newey_west_var

SCHEMA="finite_sample_inference_calibration_v1"
SAMPLE_SIZES=(64,128)
HORIZONS=(1,4)
AR_VALUES=(0.,.6)
EFFECTS={"joint_null":(0.,0.,0.,0.),"mixed":(0.,0.,.25,.5)}
REPLICATES=48
BLOCK_LENGTHS=(4,12)
BOOT_DRAWS=199
FAMILY_SIZE=4
COMMON_CORRELATION=.5
ALPHA=.05
BASE_SEED=5729
METHODS=("iid_t","dm_hac","block_4","block_12")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_loss_differences(n: int,h: int,phi: float,pattern: str,replicate: int) -> np.ndarray:
    """Unit variance Gaussian differential with stationary AR and overlapping MA.

    E[d_t,j] is exactly the preselected effect. Common shocks induce
    cross-hypothesis dependence and adjacent h-period windows overlap.
    """
    if n not in SAMPLE_SIZES or h not in HORIZONS or phi not in AR_VALUES or pattern not in EFFECTS or not 0<=replicate<REPLICATES:
        raise ValueError("unregistered synthetic design cell")
    # Shared innovations across effect patterns isolate the effect perturbation.
    seed=np.random.SeedSequence([BASE_SEED,n,h,AR_VALUES.index(phi),replicate])
    rng=np.random.default_rng(seed)
    length=n+h-1
    common=rng.normal(size=(length,1))
    independent=rng.normal(size=(length,FAMILY_SIZE))
    shocks=np.sqrt(COMMON_CORRELATION)*common+np.sqrt(1-COMMON_CORRELATION)*independent
    state=np.empty_like(shocks)
    state[0]=shocks[0]
    for i in range(1,length):
        state[i]=phi*state[i-1]+np.sqrt(1-phi*phi)*shocks[i]
    scale=np.sqrt(h+2*sum((h-k)*phi**k for k in range(1,h)))
    overlap=np.lib.stride_tricks.sliding_window_view(state,h,axis=0).sum(axis=-1)/scale
    return overlap+np.asarray(EFFECTS[pattern])


def squared_loss_errors(d: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    """Positive errors whose squared-loss difference benchmark-candidate equals d."""
    d=np.asarray(d,dtype=float)
    if d.ndim!=2 or not np.isfinite(d).all():
        raise ValueError("finite two-dimensional loss differentials required")
    return np.sqrt(1+np.maximum(-d,0)),np.sqrt(1+np.maximum(d,0))


def _matrix(d: np.ndarray) -> np.ndarray:
    d=np.asarray(d,dtype=float)
    if d.ndim!=2 or d.shape[1]!=FAMILY_SIZE or len(d)<8 or not np.isfinite(d).all():
        raise ValueError("finite paired four-hypothesis loss matrix required")
    if np.any(d.std(axis=0,ddof=1)<=1e-15):
        raise ValueError("degenerate loss differential")
    return d


def inference_methods(d: np.ndarray,h: int,seed: int) -> dict:
    """Every prespecified method: p-values, estimated effects and 95% intervals.

    Block percentile intervals are reported alongside the centered two-sided
    bootstrap tests, not asserted to be exact dual inversions. Same resampled
    rows are used for all four hypotheses.
    """
    d=_matrix(d)
    if h not in HORIZONS:
        raise ValueError("invalid forecast horizon")
    n=len(d)
    mean=d.mean(axis=0)
    se=d.std(axis=0,ddof=1)/np.sqrt(n)
    q=float(t.ppf(1-ALPHA/2,n-1))
    out={"iid_t":{"p":2*t.sf(np.abs(mean/se),n-1),"low":mean-q*se,"high":mean+q*se}}
    candidate,benchmark=squared_loss_errors(d)
    dm_p=[]
    hac_se=[]
    for j in range(FAMILY_SIZE):
        dm=diebold_mariano(candidate[:,j],benchmark[:,j],h=h,two_sided=True)
        dm_p.append(dm.p_two_sided)
        variance=max(newey_west_var(d[:,j],lag=h-1),newey_west_var(d[:,j],lag=None))
        hac_se.append(np.sqrt(variance/n))
    hac_se=np.asarray(hac_se)
    z=float(norm.ppf(1-ALPHA/2))
    out["dm_hac"]={"p":np.asarray(dm_p),"low":mean-z*hac_se,"high":mean+z*hac_se}
    for block in BLOCK_LENGTHS:
        rng=np.random.default_rng(np.random.SeedSequence([seed,block]))
        indices=circular_block_index_matrix(n,block,BOOT_DRAWS,rng)
        boot=d[indices].mean(axis=1)
        exceed=(np.abs(boot-mean)>=np.abs(mean)).sum(axis=0)
        out[f"block_{block}"]={
            "p":(exceed+1)/(BOOT_DRAWS+1),
            "low":np.quantile(boot,ALPHA/2,axis=0),
            "high":np.quantile(boot,1-ALPHA/2,axis=0),
        }
    return out


def _rate(events: np.ndarray) -> dict:
    """Exact binomial MC interval across independent simulated panels."""
    events=np.asarray(events,dtype=bool)
    k=int(events.sum())
    n=len(events)
    row=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":row["ci_low"],"mc_ci_high":row["ci_high"]}


def _summarize(records: list[dict],truth: np.ndarray) -> dict:
    raw=np.array([r["raw"] for r in records])
    adjusted=np.array([r["adjusted"] for r in records])
    lo=np.array([r["low"] for r in records])
    hi=np.array([r["high"] for r in records])
    mean=np.array([r["mean"] for r in records])
    null=truth==0
    signal=~null
    raw_reject=raw<=ALPHA
    reject=adjusted<=ALPHA
    coverage=(lo<=truth)&(truth<=hi)
    result={
        "raw_per_hypothesis_rejection":[_rate(raw_reject[:,j]) for j in range(FAMILY_SIZE)],
        "holm_per_hypothesis_rejection":[_rate(reject[:,j]) for j in range(FAMILY_SIZE)],
        "raw_false_rejection_family_rate":_rate(np.any(raw_reject[:,null],axis=1)),
        "holm_false_rejection_family_rate":_rate(np.any(reject[:,null],axis=1)),
        "marginal_interval_coverage":[_rate(coverage[:,j]) for j in range(FAMILY_SIZE)],
        "all_intervals_cover":_rate(np.all(coverage,axis=1)),
        "mean_estimation_bias":(mean-truth).mean(axis=0).tolist(),
        "mean_interval_width":(hi-lo).mean(axis=0).tolist(),
        "holm_any_planted_detection":_rate(np.any(reject[:,signal],axis=1)) if signal.any() else None,
        "holm_all_planted_detection":_rate(np.all(reject[:,signal],axis=1)) if signal.any() else None,
    }
    return result


def run_calibration() -> dict:
    """Run complete predeclared 16 design cells, four methods each, 48 replicates."""
    cells=[]
    for n in SAMPLE_SIZES:
        for h in HORIZONS:
            for phi in AR_VALUES:
                for pattern,effects in EFFECTS.items():
                    truth=np.asarray(effects)
                    records={m:[] for m in METHODS}
                    input_hashes=[]
                    for replicate in range(REPLICATES):
                        d=generate_loss_differences(n,h,phi,pattern,replicate)
                        input_hashes.append(hashlib.sha256(np.asarray(d,dtype="<f8").tobytes()).hexdigest())
                        seed=BASE_SEED+replicate
                        values=inference_methods(d,h,seed)
                        for method,result in values.items():
                            records[method].append({"raw":result["p"],"adjusted":holm_adjust(result["p"]),
                                                    "low":result["low"],"high":result["high"],"mean":d.mean(axis=0)})
                    cells.append({"n":n,"h":h,"ar":phi,"pattern":pattern,"truth":list(effects),
                                  "input_sequence_sha256":_digest(input_hashes),
                                  "methods":{m:_summarize(records[m],truth) for m in METHODS}})
    package=Path(__file__).resolve().parents[1]
    source_files=("validate/inference_calibration.py","validate/bootstrap.py","validate/dm.py",
                  "validate/spa.py","validate/robustness.py","validate/inputs.py")
    body={
        "schema":SCHEMA,"scope":"synthetic_monte_carlo_not_registered_or_market_calibration_proof",
        "config":{"sample_sizes":list(SAMPLE_SIZES),"horizons":list(HORIZONS),"ar_values":list(AR_VALUES),
                  "effects":{k:list(v) for k,v in EFFECTS.items()},"replicates_per_cell":REPLICATES,
                  "base_seed":BASE_SEED,"common_correlation":COMMON_CORRELATION,"family_size":FAMILY_SIZE,
                  "block_lengths":list(BLOCK_LENGTHS),"bootstrap_draws":BOOT_DRAWS,
                  "alpha":ALPHA,"methods":list(METHODS)},
        "source_sha256":_digest({name:hashlib.sha256((package/name).read_bytes()).hexdigest() for name in source_files}),
        "cells":cells,"total_independent_panel_replicates_per_pattern":len(SAMPLE_SIZES)*len(HORIZONS)*len(AR_VALUES)*REPLICATES,
        "note":"Panels use common random numbers between effect patterns; uncertainty intervals are per-cell binomial simulation intervals, not simultaneous. No method or block selected.",
    }
    return {**body,"receipt_sha256":_digest(body)}


def verify_calibration(receipt: dict) -> bool:
    """Check canonical receipt hash and exact predeclared cell/method cardinality."""
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(n,h,phi,pattern) for n in SAMPLE_SIZES for h in HORIZONS for phi in AR_VALUES for pattern in EFFECTS}
        actual={(r["n"],r["h"],r["ar"],r["pattern"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected) and all(set(r["methods"])==set(METHODS) for r in receipt["cells"])
    except (KeyError,TypeError,ValueError):
        return False
