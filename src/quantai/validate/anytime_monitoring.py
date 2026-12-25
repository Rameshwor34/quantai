"""Controlled sequential monitoring vs anytime-valid evidence.

Bounded synthetic Rademacher loss signs only; e-process validity requires
E[X_t | past] <= 0, not merely marginal mean zero. Persistent Markov signs
are deliberately outside that assumption. No market or registered evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from scipy.stats import binom

from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="synthetic_anytime_monitoring_v1"
HORIZON=400
LOOKS=tuple(range(25,HORIZON+1,25))
ALPHA=.05
REPLICATES=512
BASE_SEED=1647
BET_GRID=(.05,.10,.20,.40)
ADAPTIVE_CAP=.5
REGIMES=("iid_null","iid_alt55","iid_alt60","conditional_null","markov_marginal_null_violation")
METHODS=("terminal_binomial","naive_repeated_binomial","bonferroni_looks","mixture_e_process","adaptive_e_process")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_path(regime: str,replicate: int) -> tuple[np.ndarray,np.ndarray]:
    """Fixed shared random uniforms; conditional probabilities explicitly returned."""
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown predeclared monitoring regime")
    uniforms=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate])).random(HORIZON)
    x=np.empty(HORIZON,dtype=float)
    probabilities=np.empty(HORIZON,dtype=float)
    for i,u in enumerate(uniforms):
        if regime=="iid_null":
            p=.5
        elif regime=="iid_alt55":
            p=.55
        elif regime=="iid_alt60":
            p=.60
        elif regime=="conditional_null":
            p=.5 if i==0 or x[i-1]<0 else .35
        else:
            p=.5 if i==0 else .8 if x[i-1]>0 else .2
        probabilities[i]=p
        x[i]=1. if u<p else -1.
    return x,probabilities


def _bounded(x: np.ndarray) -> np.ndarray:
    values=np.asarray(x,dtype=float)
    if values.ndim!=1 or len(values)==0 or not np.isfinite(values).all() or (np.abs(values)>1).any():
        raise ValueError("bounded finite nonempty increments in [-1,1] required")
    return values


def log_mixture_e(x: np.ndarray) -> np.ndarray:
    """log of average product(1+lambda X_t), including starting E_0=1."""
    values=_bounded(x)
    bets=np.asarray(BET_GRID)
    logs=np.cumsum(np.log1p(values[:,None]*bets),axis=0)
    return np.r_[0.,logsumexp(logs,axis=1)-np.log(len(bets))]


def adaptive_bets(x: np.ndarray) -> np.ndarray:
    """Predictable clipped past-mean bet; first bet zero, no current observation."""
    values=_bounded(x)
    past=np.r_[0.,np.cumsum(values[:-1])/np.arange(1,len(values))]
    return np.clip(past,0,ADAPTIVE_CAP)


def log_adaptive_e(x: np.ndarray) -> np.ndarray:
    values=_bounded(x)
    bets=adaptive_bets(values)
    return np.r_[0.,np.cumsum(np.log1p(bets*values))]


def anytime_p(log_e: np.ndarray) -> np.ndarray:
    """Running-max e-process p bound, valid under stated conditional null."""
    values=np.asarray(log_e,dtype=float)
    if values.ndim!=1 or not len(values) or not np.isfinite(values).all() or values[0]!=0:
        raise ValueError("finite log e-path starting at zero required")
    return np.exp(-np.maximum.accumulate(values))


def exact_look_p(x: np.ndarray) -> np.ndarray:
    values=_bounded(x)
    if len(values)!=HORIZON or not np.isin(values,[-1.,1.]).all():
        raise ValueError("exact binomial monitoring requires full Rademacher path")
    successes=np.cumsum(values>0)[np.asarray(LOOKS)-1]
    return np.asarray(binom.sf(successes-1,np.asarray(LOOKS),.5))


def _first(values: np.ndarray,steps: np.ndarray,threshold: float) -> int | None:
    hit=np.flatnonzero(values<=threshold)
    return int(steps[hit[0]]) if len(hit) else None


def monitor_path(x: np.ndarray) -> dict:
    """All fixed decision rules; no selection among methods after observing path."""
    looks=exact_look_p(x)
    mix=anytime_p(log_mixture_e(x))
    adaptive=anytime_p(log_adaptive_e(x))
    first={
        "terminal_binomial":HORIZON if looks[-1]<=ALPHA else None,
        "naive_repeated_binomial":_first(looks,np.asarray(LOOKS),ALPHA),
        "bonferroni_looks":_first(looks,np.asarray(LOOKS),ALPHA/len(LOOKS)),
        "mixture_e_process":_first(mix,np.arange(HORIZON+1),ALPHA),
        "adaptive_e_process":_first(adaptive,np.arange(HORIZON+1),ALPHA),
    }
    return {"first_crossing":first,"terminal_binomial_p":float(looks[-1]),
            "min_naive_look_p":float(looks.min()),"mixture_anytime_p":float(mix[-1]),
            "adaptive_anytime_p":float(adaptive[-1])}


def _rate(events: list[bool]) -> dict:
    k=sum(events)
    n=len(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def run_monitoring_study() -> dict:
    """Five fixed regimes, 512 independent simulated paths per regime."""
    cells=[]
    for regime in REGIMES:
        paths={method:[] for method in METHODS}
        hashes=[]
        max_probability=0.
        conditional_violations=0
        sign_means=[]
        for replicate in range(REPLICATES):
            x,p=generate_path(regime,replicate)
            hashes.append(hashlib.sha256(np.asarray(x,dtype="<f8").tobytes()).hexdigest())
            max_probability=max(max_probability,float(p.max()))
            conditional_violations+=int((p>.5).sum())
            sign_means.append(float(x.mean()))
            result=monitor_path(x)
            for method in METHODS:
                paths[method].append(result["first_crossing"][method])
        methods={}
        for method,first in paths.items():
            crossing=[v for v in first if v is not None]
            methods[method]={"crossing":_rate([v is not None for v in first]),
                             "mean_first_crossing_conditional":float(np.mean(crossing)) if crossing else None,
                             "median_first_crossing_conditional":float(np.median(crossing)) if crossing else None,
                             "restricted_mean_crossing_time":float(np.mean([v if v is not None else HORIZON for v in first]))}
        valid=regime in {"iid_null","conditional_null"}
        cells.append({
            "regime":regime,"conditional_null_valid":valid,
            "marginal_zero_but_conditional_null_invalid":regime=="markov_marginal_null_violation",
            "observed_mean_sign":float(np.mean(sign_means)),"max_conditional_positive_probability":max_probability,
            "conditional_null_violating_steps":conditional_violations,
            "input_sequence_sha256":_digest(hashes),"methods":methods,
        })
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_sequential_evidence_not_market_or_registered_validation",
          "config":{"horizon":HORIZON,"looks":list(LOOKS),"alpha":ALPHA,"replicates":REPLICATES,
                    "base_seed":BASE_SEED,"bet_grid":list(BET_GRID),"adaptive_cap":ADAPTIVE_CAP,
                    "regimes":list(REGIMES),"methods":list(METHODS)},
          "assumptions":{
              "binomial":"iid Rademacher p=.5 or stochastic dominance when each predictable conditional probability <=.5",
              "e_process":"bounded X in [-1,1] and predictable lambda in [0,1], E[X|past]<=0; each product factor has conditional expectation <=1, mixture remains nonnegative supermartingale; Ville bound applies",
              "markov_stress":"stationary marginal mean zero, positive conditional mean after positive sign; validity assumption intentionally violated",
          },
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in ("anytime_monitoring.py","robustness.py")}),
          "cells":cells,
          "note":"Common random uniforms across regimes; independent paths within each cell. Exact binomial Monte Carlo intervals per cell, not simultaneous. Crossing proportions in alternatives are detection rates, not false positives. Markov stress is not a conditional-null false-positive estimate."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_monitoring_receipt(receipt: dict) -> bool:
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        return ([r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["methods"])==set(METHODS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
