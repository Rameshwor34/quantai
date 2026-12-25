"""Synthetic selective prediction and abstention under distribution shift.

Calibration-only confidence thresholds, fixed conditional risk target and
coverage targets. Exact one-sided binomial CP bounds are simultaneous via
Bonferroni for the fixed calibration threshold family under iid calibration
rows; they do not guarantee future risk after shift. Oracle is diagnostic only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import expit
from scipy.stats import beta, t

from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="synthetic_selective_abstention_v1"
REGIMES=("stationary","covariate_shift","concept_ranking_shift")
REPLICATES=32
BASE_SEED=1727
N_CAL=512
N_TEST=1024
CONFIDENCE_CUTOFFS=(.5,.6,.7,.8,.9)
COVERAGE_TARGETS=(.25,.50,.75)
RISK_TARGET=.15
ABSTENTION_COST=.15
ALPHA=.05
POLICIES=("risk_calibration_control","coverage_25","coverage_50","coverage_75")
COMPARATORS=("confidence","random_matched_count","oracle_matched_count")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_cohorts(regime: str,replicate: int) -> dict:
    """Known-p event DGP with identical calibration cohorts across regimes.

    In concept-ranking shift, the test group-1 conditional logit flips sign;
    model forecast and uncertainty rank do not change.
    """
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen selective design cell")
    out={}
    for j,(phase,n) in enumerate((("calibration",N_CAL),("test",N_TEST))):
        rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,j]))
        x=rng.normal(size=n)
        g=(rng.random(n)<.4).astype(int)
        if phase=="test" and regime=="covariate_shift":
            x=x+1.2
        logits=-.7+2*x+.5*g
        q=expit(logits)
        true_logits=np.where(g==1,-logits,logits) if phase=="test" and regime=="concept_ranking_shift" else logits
        p=expit(true_logits)
        y=(rng.random(n)<p).astype(int)
        out[phase]={"x":x,"group":g,"forecast":q,"true_p":p,"y":y}
    return out


def cp_upper(errors: int,n: int,alpha: float) -> float:
    """One-sided exact Clopper-Pearson upper binomial probability bound."""
    if (isinstance(errors,bool) or isinstance(n,bool) or not isinstance(errors,(int,np.integer))
            or not isinstance(n,(int,np.integer)) or not 0<=errors<=n or n<1 or not 0<alpha<1):
        raise ValueError("invalid binomial bound inputs")
    return 1. if errors==n else float(beta.ppf(1-alpha,errors+1,n-errors))


def _forecast(q: np.ndarray) -> np.ndarray:
    q=np.asarray(q,dtype=float)
    if q.ndim!=1 or not len(q) or not np.isfinite(q).all() or ((q<0)|(q>1)).any():
        raise ValueError("finite binary probabilities in [0,1] required")
    return q


def _confidence(q: np.ndarray) -> np.ndarray:
    return np.maximum(q,1-q)


def fit_thresholds(calibration: dict) -> dict:
    """Predeclared threshold family only; no test labels or true probabilities."""
    q=_forecast(calibration["forecast"])
    y=np.asarray(calibration["y"])
    if y.shape!=q.shape or not np.isin(y,[0,1]).all():
        raise ValueError("calibration label mismatch")
    confidence=_confidence(q)
    error=(q>=.5)!=y
    candidates=[]
    for cutoff in CONFIDENCE_CUTOFFS:
        accepted=confidence>=cutoff
        n=int(accepted.sum())
        k=int(error[accepted].sum())
        upper=cp_upper(k,n,ALPHA/len(CONFIDENCE_CUTOFFS)) if n else None
        candidates.append({"cutoff":cutoff,"accepted":n,"errors":k,"upper_bound":upper,
                           "qualifies":bool(upper is not None and upper<=RISK_TARGET)})
    qualifying=[r for r in candidates if r["qualifies"]]
    chosen=max(qualifying,key=lambda row:row["accepted"]) if qualifying else None
    thresholds={"risk_calibration_control":chosen["cutoff"] if chosen is not None else None}
    for coverage in COVERAGE_TARGETS:
        thresholds[f"coverage_{int(100*coverage)}"]=float(np.quantile(confidence,1-coverage,method="higher"))
    return {"thresholds":thresholds,"risk_family":candidates,
            "risk_upper_bound":chosen["upper_bound"] if chosen is not None else None}


def issue_acceptance(forecast: np.ndarray,threshold: float | None) -> np.ndarray:
    q=_forecast(forecast)
    if threshold is None:
        return np.zeros(len(q),dtype=bool)
    if not np.isfinite(threshold) or not .5<=threshold<=1:
        raise ValueError("invalid frozen acceptance threshold")
    return _confidence(q)>=threshold


def selective_metrics(q: np.ndarray,p: np.ndarray,y: np.ndarray,accepted: np.ndarray) -> dict:
    """Separate observed loss from known expected predicted-class error risk."""
    q=_forecast(q)
    p,y,accepted=np.asarray(p,dtype=float),np.asarray(y),np.asarray(accepted)
    if (p.shape!=q.shape or y.shape!=q.shape or accepted.shape!=q.shape or accepted.dtype!=bool
            or not np.isfinite(p).all() or ((p<0)|(p>1)).any() or not np.isin(y,[0,1]).all()):
        raise ValueError("misaligned predicted classes, labels or acceptance")
    predicted=q>=.5
    observed=predicted!=y
    expected=np.where(predicted,1-p,p)
    count=int(accepted.sum())
    n=len(q)
    coverage=count/n
    observed_risk=float(observed[accepted].mean()) if count else None
    expected_risk=float(expected[accepted].mean()) if count else None
    observed_total=float((observed[accepted].sum()+ABSTENTION_COST*(n-count))/n)
    expected_total=float((expected[accepted].sum()+ABSTENTION_COST*(n-count))/n)
    return {"observations":n,"accepted":count,"coverage":coverage,
            "observed_accepted_risk":observed_risk,"known_expected_accepted_risk":expected_risk,
            "accepted_errors":int(observed[accepted].sum()),"observed_selective_loss":observed_total,
            "known_expected_selective_loss":expected_total,
            "expected_loss_identity_error":expected_total-(coverage*(expected_risk or 0)+(1-coverage)*ABSTENTION_COST)}


def matched_comparators(q: np.ndarray,p: np.ndarray,accepted: np.ndarray,seed: int) -> dict:
    """Exact same-count random and synthetic oracle (no test labels used)."""
    q=_forecast(q)
    p=np.asarray(p,dtype=float)
    accepted=np.asarray(accepted)
    if p.shape!=q.shape or not np.isfinite(p).all() or ((p<0)|(p>1)).any() or accepted.shape!=q.shape or accepted.dtype!=bool:
        raise ValueError("invalid matched acceptance comparison")
    n=len(q)
    count=int(accepted.sum())
    random=np.zeros(n,dtype=bool)
    random[np.random.default_rng(seed).permutation(n)[:count]]=True
    expected=np.where(q>=.5,1-p,p)
    oracle=np.zeros(n,dtype=bool)
    oracle[np.argsort(expected,kind="stable")[:count]]=True
    return {"confidence":accepted,"random_matched_count":random,"oracle_matched_count":oracle}


def evaluate_panel(regime: str,replicate: int) -> dict:
    cohorts=generate_cohorts(regime,replicate)
    fit=fit_thresholds(cohorts["calibration"])
    test=cohorts["test"]
    q,p,y=test["forecast"],test["true_p"],test["y"]
    rows={}
    for j,policy in enumerate(POLICIES):
        accepted=issue_acceptance(q,fit["thresholds"][policy])
        comparators=matched_comparators(q,p,accepted,BASE_SEED+100*replicate+j)
        rows[policy]={}
        for method,mask in comparators.items():
            overall=selective_metrics(q,p,y,mask)
            subgroup={}
            for group in (0,1):
                keep=test["group"]==group
                subgroup[str(group)]=selective_metrics(q[keep],p[keep],y[keep],mask[keep])
            rows[policy][method]={"overall":overall,"subgroups":subgroup}
    raw=b"".join(np.asarray(cohorts[phase][key],dtype="<f8").tobytes() for phase in ("calibration","test")
                 for key in ("x","group","forecast","true_p","y"))
    return {"input_sha256":hashlib.sha256(raw).hexdigest(),"fit":fit,"policies":rows}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":center,"mc_ci_low":center-half if half is not None else None,
            "mc_ci_high":center+half if half is not None else None,"defined_panels":len(x)}


def _rate(events: list[bool]) -> dict:
    n=len(events)
    if not n:
        return {"count":0,"panels":0,"rate":None,"mc_ci_low":None,"mc_ci_high":None}
    k=sum(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"panels":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def _summarize(rows: list[dict]) -> dict:
    fields=("coverage","observed_accepted_risk","known_expected_accepted_risk","observed_selective_loss","known_expected_selective_loss")
    accepted=[r for r in rows if r["accepted"]>0]
    return {**{field:_mean_interval([r[field] for r in rows]) for field in fields},
            "abstain_all_rate":_rate([r["accepted"]==0 for r in rows]),
            "accepted_total_descriptive":sum(r["accepted"] for r in rows),
            "observed_error_above_target_among_defined":_rate([r["observed_accepted_risk"]>RISK_TARGET for r in accepted]),
            "expected_risk_above_target_among_defined":_rate([r["known_expected_accepted_risk"]>RISK_TARGET for r in accepted]),
            "max_expected_loss_identity_error":max(abs(r["expected_loss_identity_error"]) for r in rows)}


def run_selective_study() -> dict:
    cells=[]
    for regime in REGIMES:
        panels=[evaluate_panel(regime,r) for r in range(REPLICATES)]
        policies={}
        for policy in POLICIES:
            summary={}
            for method in COMPARATORS:
                rows=[r["policies"][policy][method] for r in panels]
                summary[method]={"overall":_summarize([r["overall"] for r in rows]),
                    "subgroups":{g:_summarize([r["subgroups"][g] for r in rows]) for g in ("0","1")},
                    "coverage_gap_group1_minus_group0":_mean_interval([r["subgroups"]["1"]["coverage"]-r["subgroups"]["0"]["coverage"] for r in rows])}
            policies[policy]=summary
        cells.append({"regime":regime,"input_sequence_sha256":_digest([r["input_sha256"] for r in panels]),
                      "risk_threshold_selected_rate":_rate([r["fit"]["risk_upper_bound"] is not None for r in panels]),
                      "risk_threshold_counts":{str(c):sum(r["fit"]["thresholds"]["risk_calibration_control"]==c for r in panels) for c in CONFIDENCE_CUTOFFS},
                      "policies":policies})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_selective_abstention_not_market_operational_or_registered_evidence",
          "config":{"regimes":list(REGIMES),"replicates":REPLICATES,"base_seed":BASE_SEED,"n_calibration":N_CAL,"n_test":N_TEST,
                    "confidence_cutoffs":list(CONFIDENCE_CUTOFFS),"coverage_targets":list(COVERAGE_TARGETS),
                    "risk_target":RISK_TARGET,"alpha":ALPHA,"abstention_cost":ABSTENTION_COST},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                  for name in ("selective_abstention.py","robustness.py")}),
          "cells":cells,
          "note":"CP selection bounds are simultaneous for fixed cutoffs under iid calibration rows, not under arbitrary future shift. MC inference uses seed-panel summaries, not pooled accepted rows; conditional risk undefined when no acceptance. Random/known-p oracle same count are diagnostic only."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_selective_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["policies"])==set(POLICIES) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
