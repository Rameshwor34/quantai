"""Predeclared practical equivalence vs ordinary zero-difference nonrejection.

Controlled Gaussian paired-loss differential simulations only. IID TOST is
valid under its model; HAC normal and circular-block percentile procedures
are finite-sample sensitivity diagnostics, not exact equivalence guarantees.
No registered outcomes, market data or post-result margin selection.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import norm, t

from quantai.validate.bootstrap import circular_block_index_matrix
from quantai.validate.robustness import monte_carlo_tail_interval
from quantai.validate.spa import newey_west_var

SCHEMA="synthetic_equivalence_calibration_v1"
MARGIN=.20
ALPHA=.05
SAMPLE_SIZES=(64,256)
AR_VALUES=(0.,.6)
EFFECTS=(-.35,-.20,0.,.10,.20,.35)
REPLICATES=96
BASE_SEED=1607
BLOCK_LEN=12
BOOT_DRAWS=199
METHODS=("iid_t_tost","hac_normal_tost","block_12_percentile")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_difference(n: int,phi: float,mu: float,replicate: int) -> np.ndarray:
    """Stationary unit-variance Gaussian AR(1) with exactly known mean."""
    if n not in SAMPLE_SIZES or phi not in AR_VALUES or mu not in EFFECTS or not 0<=replicate<REPLICATES:
        raise ValueError("unknown predeclared design cell")
    z=np.random.default_rng(np.random.SeedSequence([BASE_SEED,n,replicate])).normal(size=n)
    x=np.empty(n)
    x[0]=z[0]
    for j in range(1,n):
        x[j]=phi*x[j-1]+np.sqrt(1-phi*phi)*z[j]
    return x+mu


def finite_mean_variance(n: int,phi: float) -> float:
    """Exact variance of n-period sample mean for stationary AR with variance 1."""
    if isinstance(n,bool) or not isinstance(n,(int,np.integer)) or n<1 or not np.isfinite(phi) or not -1<phi<1:
        raise ValueError("invalid stationary AR parameters")
    return float((n+2*sum((n-k)*phi**k for k in range(1,n)))/n**2)


def _classify(low90: float,high90: float,low95: float,high95: float) -> dict:
    equivalent=low90>-MARGIN and high90<MARGIN
    zero_rejected=low95>0 or high95<0
    outcome=("equivalent_and_zero_rejected" if zero_rejected else "equivalent_and_zero_not_rejected") if equivalent else (
        "difference_only_not_equivalent" if zero_rejected else "inconclusive_not_equivalent")
    return {"equivalent":bool(equivalent),"zero_rejected":bool(zero_rejected),"outcome":outcome,
            "meaningful_superiority":bool(low95>MARGIN),"meaningful_inferiority":bool(high95<-MARGIN)}


def tost_from_summary(mean: float,se: float,*,df: int | None=None) -> dict:
    """Two one-sided tests with fixed equivalence margin and chosen reference law.

    H0 is mu <= -margin OR mu >= margin. Reject both one-sided nulls to
    claim equivalence. Separate two-sided zero test is not its logical negation.
    """
    if not np.isfinite(mean) or not np.isfinite(se) or se<=0 or (df is not None and (not isinstance(df,(int,np.integer)) or df<1)):
        raise ValueError("valid positive standard error and degrees of freedom required")
    distribution=norm if df is None else t(df=df)
    p_lower=float(distribution.sf((mean+MARGIN)/se))
    p_upper=float(distribution.cdf((mean-MARGIN)/se))
    p_zero=float(2*distribution.sf(abs(mean/se)))
    q90=float(distribution.ppf(1-ALPHA))
    q95=float(distribution.ppf(1-ALPHA/2))
    low90,high90=mean-q90*se,mean+q90*se
    low95,high95=mean-q95*se,mean+q95*se
    out=_classify(low90,high90,low95,high95)
    return {"mean":float(mean),"standard_error":float(se),"p_lower":p_lower,"p_upper":p_upper,
            "tost_p":max(p_lower,p_upper),"zero_p":p_zero,
            "ci90":[low90,high90],"ci95":[low95,high95],**out}


def run_methods(difference: np.ndarray,bootstrap_seed: int) -> dict:
    x=np.asarray(difference,dtype=float)
    if x.ndim!=1 or len(x)<=BLOCK_LEN or not np.isfinite(x).all() or x.std(ddof=1)<=1e-15:
        raise ValueError("nondegenerate finite paired loss series required")
    n=len(x)
    mean=float(x.mean())
    iid=float(x.std(ddof=1)/np.sqrt(n))
    hac=float(np.sqrt(newey_west_var(x,lag=None)/n))
    out={"iid_t_tost":tost_from_summary(mean,iid,df=n-1),
         "hac_normal_tost":tost_from_summary(mean,hac)}
    rng=np.random.default_rng(bootstrap_seed)
    ix=circular_block_index_matrix(n,BLOCK_LEN,BOOT_DRAWS,rng)
    boots=x[ix].mean(axis=1)
    l90,u90,l95,u95=map(float,np.quantile(boots,[.05,.95,.025,.975]))
    out["block_12_percentile"]={
        "mean":mean,"standard_error":float(boots.std(ddof=1)),
        "ci90":[l90,u90],"ci95":[l95,u95],
        "tost_p":None,"zero_p":None,
        **_classify(l90,u90,l95,u95),
    }
    return out


def _rate(events: list[bool]) -> dict:
    k=sum(events)
    n=len(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def _summarize(records: list[dict],mu: float,true_se: float) -> dict:
    outcomes=("equivalent_and_zero_rejected","equivalent_and_zero_not_rejected","difference_only_not_equivalent","inconclusive_not_equivalent")
    eq=[r["equivalent"] for r in records]
    return {
        "equivalence_rate":_rate(eq),
        "false_equivalence_rate":_rate(eq) if abs(mu)>=MARGIN else None,
        "equivalence_power":_rate(eq) if abs(mu)<MARGIN else None,
        "ordinary_zero_nonrejection":_rate([not r["zero_rejected"] for r in records]),
        "joint_outcomes":{name:_rate([r["outcome"]==name for r in records]) for name in outcomes},
        "meaningful_superiority_rate":_rate([r["meaningful_superiority"] for r in records]),
        "meaningful_inferiority_rate":_rate([r["meaningful_inferiority"] for r in records]),
        "ci90_coverage":_rate([r["ci90"][0]<=mu<=r["ci90"][1] for r in records]),
        "ci95_coverage":_rate([r["ci95"][0]<=mu<=r["ci95"][1] for r in records]),
        "mean_estimated_se":float(np.mean([r["standard_error"] for r in records])),
        "mean_se_ratio_to_true":float(np.mean([r["standard_error"] for r in records])/true_se),
        "mean_ci90_width":float(np.mean([r["ci90"][1]-r["ci90"][0] for r in records])),
        "mean_estimation_bias":float(np.mean([r["mean"]-mu for r in records])),
    }


def run_equivalence_calibration() -> dict:
    """Complete frozen grid: 24 cells, 96 panels each, no selected best method."""
    cells=[]
    for n in SAMPLE_SIZES:
        for phi in AR_VALUES:
            var=finite_mean_variance(n,phi)
            true_se=np.sqrt(var)
            for mu in EFFECTS:
                results={method:[] for method in METHODS}
                hashes=[]
                for replicate in range(REPLICATES):
                    x=generate_difference(n,phi,mu,replicate)
                    hashes.append(hashlib.sha256(np.asarray(x,dtype="<f8").tobytes()).hexdigest())
                    for name,record in run_methods(x,BASE_SEED+replicate).items():
                        results[name].append(record)
                cells.append({
                    "n":n,"ar":phi,"true_effect":mu,"true_equivalent":abs(mu)<MARGIN,
                    "true_mean_variance":var,"known_effective_n":1/var,
                    "input_sequence_sha256":_digest(hashes),
                    "methods":{m:_summarize(results[m],mu,true_se) for m in METHODS},
                })
    source=Path(__file__).resolve().parent
    body={
        "schema":SCHEMA,"scope":"synthetic_practical_equivalence_not_registered_or_market_evidence",
        "config":{"margin":MARGIN,"alpha":ALPHA,"sample_sizes":list(SAMPLE_SIZES),"ar_values":list(AR_VALUES),
                  "effects":list(EFFECTS),"replicates":REPLICATES,"base_seed":BASE_SEED,
                  "block_length":BLOCK_LEN,"bootstrap_draws":BOOT_DRAWS,"methods":list(METHODS)},
        "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in
                                  ("equivalence_calibration.py","bootstrap.py","spa.py","robustness.py")}),
        "cells":cells,
        "note":"Shared random draws across matched effects and dependence settings; each cell uses independent simulated panels. Monte Carlo intervals are per-cell, not simultaneous. Block percentile equivalence is not exact TOST. Failure to reject zero is not evidence of equivalence.",
    }
    return {**body,"receipt_sha256":_digest(body)}


def verify_equivalence_receipt(receipt: dict) -> bool:
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(n,p,m) for n in SAMPLE_SIZES for p in AR_VALUES for m in EFFECTS}
        actual={(r["n"],r["ar"],r["true_effect"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected) and all(set(r["methods"])==set(METHODS) for r in receipt["cells"])
    except (KeyError,TypeError,ValueError):
        return False
