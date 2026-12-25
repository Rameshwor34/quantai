"""Synthetic rare upper-tail VaR vs expected-shortfall verification.

FZ0 is the upper-loss sign transform of Patton, Ziegel and Chen (2019),
Equation 6, Journal of Econometrics 211:388-413:
https://public.econ.duke.edu/~ap172/Patton_Ziegel_Chen_JoE_2019.pdf#page=3
Set return Y=-L, lower-return VaR v=-q, ES e=-s. For positive upper-loss
q and s>=q, loss score = max(L-q,0)/(alpha*s)+q/s+log(s)-1.
Synthetic marginal law only; no market or registered risk backtest.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="synthetic_rare_tail_verification_v1"
TAILS=(.01,.05)
SCALES=(.25,1.)
SAMPLE_SIZES=(500,2000)
DEPENDENCE=("iid","clustered")
ES_FORECASTS=(1.25,2.,3.)
Q=1.
PERSIST=.6
REPLICATES=64
BASE_SEED=1927


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def transition_probabilities(alpha: float,dependence: str) -> tuple[float,float]:
    """Stationary P(hit|no hit), P(hit|hit), exact marginal P(hit)=alpha."""
    if not 0<alpha<1 or dependence not in DEPENDENCE:
        raise ValueError("invalid tail frequency or dependence")
    if dependence=="iid":
        return alpha,alpha
    p01=alpha*(1-PERSIST)/(1-alpha)
    if p01>1:
        raise ValueError("infeasible stationary clustered transition")
    return p01,PERSIST


def generate_losses(n: int,alpha: float,scale: float,dependence: str,replicate: int) -> tuple[np.ndarray,np.ndarray]:
    """Uniform bulk on [0,1]; tail 1+Exp(scale), stationary hit process."""
    if n not in SAMPLE_SIZES or alpha not in TAILS or scale not in SCALES or dependence not in DEPENDENCE or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen rare-tail design cell")
    rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate]))
    u=rng.random(max(SAMPLE_SIZES))[:n]
    bulk=rng.random(max(SAMPLE_SIZES))[:n]
    severity=rng.exponential(size=max(SAMPLE_SIZES))[:n]
    p01,p11=transition_probabilities(alpha,dependence)
    hits=np.empty(n,dtype=bool)
    hits[0]=u[0]<alpha
    for i in range(1,n):
        hits[i]=u[i]<(p11 if hits[i-1] else p01)
    losses=np.where(hits,1+scale*severity,bulk)
    return losses,hits


def _losses(losses: np.ndarray) -> np.ndarray:
    x=np.asarray(losses,dtype=float)
    if x.ndim!=1 or not len(x) or not np.isfinite(x).all() or (x<0).any():
        raise ValueError("finite nonnegative synthetic upper losses required")
    return x


def quantile_score(losses: np.ndarray,q: float,alpha: float) -> np.ndarray:
    x=_losses(losses)
    if not np.isfinite(q) or q<=0 or not 0<alpha<1:
        raise ValueError("invalid upper quantile forecast")
    e=x-q
    return np.where(e>=0,(1-alpha)*e,-alpha*e)


def fz0_score(losses: np.ndarray,q: float,es: float,alpha: float) -> np.ndarray:
    """Canonical FZ0 Equation 6 transformed from negative returns to losses."""
    x=_losses(losses)
    if not np.isfinite([q,es,alpha]).all() or not 0<q<=es or not 0<alpha<1:
        raise ValueError("require positive VaR <= ES and valid upper tail probability")
    return np.maximum(x-q,0)/(alpha*es)+q/es+np.log(es)-1


def expected_excess(q: float,alpha: float,scale: float) -> float:
    """Exact E[(L-q)+] under the continuous mixture law."""
    if not np.isfinite([q,alpha,scale]).all() or q<=0 or scale<=0 or not 0<alpha<1:
        raise ValueError("invalid mixture parameters")
    if q<=1:
        return float((1-alpha)*(1-q)**2/2+alpha*(1-q+scale))
    return float(alpha*scale*np.exp(-(q-1)/scale))


def expected_fz0(q: float,es: float,alpha: float,scale: float) -> float:
    if not np.isfinite(es) or es<q:
        raise ValueError("invalid upper-tail ES")
    return float(expected_excess(q,alpha,scale)/(alpha*es)+q/es+np.log(es)-1)


def expected_quantile(q: float,alpha: float,scale: float) -> float:
    mean=(1-alpha)/2+alpha*(1+scale)
    return float(alpha*(q-mean)+expected_excess(q,alpha,scale))


def tail_diagnostics(losses: np.ndarray,alpha: float,dependence: str) -> dict:
    """Marginal frequency and severity, plus clustered hit diagnostics."""
    x=_losses(losses)
    p01,p11=transition_probabilities(alpha,dependence)
    hits=x>Q
    n=len(x)
    count=int(hits.sum())
    pairs=int((hits[1:]&hits[:-1]).sum())
    prior_hits=int(hits[:-1].sum())
    runs=count-pairs
    # Exact iid binomial CI is shown as a diagnostic but explicitly invalid
    # under clustered hit timing (even though marginal tail rate is unchanged).
    iid_ci=monte_carlo_tail_interval(count,n)
    no_hit=(1-alpha)*(1-p01)**(n-1)
    return {"observations":n,"hit_count":count,"hit_rate":count/n,
            "observed_conditional_severity":float(x[hits].mean()) if count else None,
            "adjacent_hit_pairs":pairs,"known_expected_adjacent_pairs":(n-1)*alpha*p11,
            "observed_p_hit_given_previous_hit":pairs/prior_hits if prior_hits else None,
            "known_p_hit_given_previous_hit":p11,"hit_runs":runs,
            "mean_run_length":count/runs if runs else None,
            "known_no_hit_probability":float(no_hit),
            "iid_binomial_interval":[iid_ci["ci_low"],iid_ci["ci_high"]],
            "iid_binomial_assumption_valid":dependence=="iid",
            "iid_interval_contains_marginal_alpha":iid_ci["ci_low"]<=alpha<=iid_ci["ci_high"]}


def evaluate_panel(n: int,alpha: float,scale: float,dependence: str,replicate: int) -> dict:
    losses,hits=generate_losses(n,alpha,scale,dependence,replicate)
    if not np.array_equal(losses>Q,hits):
        raise ValueError("synthetic tail indicator mismatch")
    truth_es=1+scale
    truth_scores=fz0_score(losses,Q,truth_es,alpha)
    known_truth=expected_fz0(Q,truth_es,alpha,scale)
    qs=float(quantile_score(losses,Q,alpha).mean())
    candidates={}
    for es in ES_FORECASTS:
        score=fz0_score(losses,Q,es,alpha)
        candidates[str(es)]={"forecast_var":Q,"forecast_es":es,"true_es":truth_es,
            "quantile_score":qs,"known_quantile_score":expected_quantile(Q,alpha,scale),
            "mean_joint_fz0":float(score.mean()),"observed_joint_regret":float((score-truth_scores).mean()),
            "known_expected_joint_regret":expected_fz0(Q,es,alpha,scale)-known_truth,
            "es_forecast_error":es-truth_es}
    return {"input_sha256":hashlib.sha256(np.asarray(losses,dtype="<f8").tobytes()).hexdigest(),
            "tail":tail_diagnostics(losses,alpha,dependence),"forecasts":candidates}


def _rate(events: list[bool]) -> dict:
    n=len(events)
    k=sum(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":center,"mc_ci_low":center-half if half is not None else None,
            "mc_ci_high":center+half if half is not None else None,"defined_panels":len(x)}


def run_rare_tail_study() -> dict:
    cells=[]
    for n in SAMPLE_SIZES:
        for alpha in TAILS:
            for scale in SCALES:
                for dependence in DEPENDENCE:
                    panels=[evaluate_panel(n,alpha,scale,dependence,r) for r in range(REPLICATES)]
                    tails=[r["tail"] for r in panels]
                    fields=("hit_count","hit_rate","observed_conditional_severity","adjacent_hit_pairs",
                            "observed_p_hit_given_previous_hit","mean_run_length")
                    summary={k:_mean_interval([r[k] for r in tails]) for k in fields}
                    summary.update({
                        "known_expected_adjacent_pairs":tails[0]["known_expected_adjacent_pairs"],
                        "known_p_hit_given_previous_hit":tails[0]["known_p_hit_given_previous_hit"],
                        "known_no_hit_probability":tails[0]["known_no_hit_probability"],
                        "no_hit_panel_rate":_rate([r["hit_count"]==0 for r in tails]),
                        "iid_binomial_assumption_valid":dependence=="iid",
                        "iid_interval_empirical_marginal_coverage":_rate([r["iid_interval_contains_marginal_alpha"] for r in tails]),
                        "severity_estimation_error_defined_panels":_mean_interval([
                            r["observed_conditional_severity"]-(1+scale) if r["observed_conditional_severity"] is not None else None for r in tails]),
                    })
                    forecasts={}
                    for es in ES_FORECASTS:
                        rows=[r["forecasts"][str(es)] for r in panels]
                        forecasts[str(es)]={k:_mean_interval([r[k] for r in rows]) for k in
                            ("quantile_score","known_quantile_score","mean_joint_fz0","observed_joint_regret","known_expected_joint_regret","es_forecast_error")}
                    cells.append({"n":n,"alpha":alpha,"tail_scale":scale,"dependence":dependence,
                                  "true_var":Q,"true_es":1+scale,"input_sequence_sha256":_digest([r["input_sha256"] for r in panels]),
                                  "tail":summary,"forecasts":forecasts})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_rare_tail_not_market_or_registered_validation",
          "config":{"sample_sizes":list(SAMPLE_SIZES),"tails":list(TAILS),"tail_scales":list(SCALES),"dependence":list(DEPENDENCE),
                    "es_forecasts":list(ES_FORECASTS),"fixed_var":Q,"tail_persistence":PERSIST,"replicates":REPLICATES,"base_seed":BASE_SEED},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in ("rare_tail_verification.py","robustness.py")}),
          "score_reference":"Patton, Ziegel and Chen (2019), Equation 6, transformed via Y=-L, v=-q, e=-ES; https://public.econ.duke.edu/~ap172/Patton_Ziegel_Chen_JoE_2019.pdf#page=3",
          "cells":cells,"note":"Known marginal (not conditional dynamic) VaR/ES targets; clustered hit process makes iid binomial intervals invalid. Per-panel MC intervals, undefined severity with zero hits excluded and reported. Common random draws across design cells. No market or operational claim."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_rare_tail_receipt(receipt: dict) -> bool:
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(n,a,s,d) for n in SAMPLE_SIZES for a in TAILS for s in SCALES for d in DEPENDENCE}
        actual={(r["n"],r["alpha"],r["tail_scale"],r["dependence"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected) and all(set(r["forecasts"])=={str(v) for v in ES_FORECASTS} for r in receipt["cells"])
    except (ValueError,TypeError,KeyError):
        return False
