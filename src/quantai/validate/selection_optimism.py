"""Controlled adaptive model selection and repeated-evaluation access audit.

Known synthetic score differentials only. The invalid arms deliberately
select using evaluation or reused holdout scores; they are not valid
strategies, p-values, market performance or registered holdout experiments.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="controlled_selection_optimism_v1"
COUNTS=(4,16,64)
CORRELATIONS=(0.,.8)
PATTERNS=("null","planted")
REPLICATES=64
BASE_SEED=1527
AR=.4
EFFECT=.25
PHASE_BARS=100
GAP=5
PHASES=("tune","test","holdout","witness")
LOOKS=(25,50,75,100)
APPARENT_SKILL_THRESHOLD=.1
ARMS=("honest_tune","invalid_test_selected","invalid_holdout_reselected","invalid_repeated_peeks")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def schedule() -> dict:
    """Each phase is independently generated; calendar gap is explicit in metadata."""
    return {phase:{"start":i*(PHASE_BARS+GAP),"end_exclusive":i*(PHASE_BARS+GAP)+PHASE_BARS}
            for i,phase in enumerate(PHASES)}


def generate_paths(count: int,correlation: float,pattern: str,replicate: int) -> tuple[dict,np.ndarray]:
    """Stationary unit-variance AR score paths, exact contemporaneous correlation.

    Nested candidate prefixes share the same seed paths. Effect patterns are
    paired common-random-number perturbations; chronological segments have
    independent innovations and independent stationary starting values.
    """
    if count not in COUNTS or correlation not in CORRELATIONS or pattern not in PATTERNS or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen design cell")
    truth=np.zeros(count)
    if pattern=="planted":
        truth[0]=EFFECT
    paths={}
    for phase_index,phase in enumerate(PHASES):
        rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,phase_index]))
        common=rng.normal(size=(PHASE_BARS,1))
        independent=rng.normal(size=(PHASE_BARS,max(COUNTS)))
        shocks=np.sqrt(correlation)*common+np.sqrt(1-correlation)*independent
        x=np.empty_like(shocks)
        x[0]=shocks[0]
        for i in range(1,PHASE_BARS):
            x[i]=AR*x[i-1]+np.sqrt(1-AR*AR)*shocks[i]
        paths[phase]=x[:,:count]+truth
    return paths,truth


def _panel(x: np.ndarray) -> np.ndarray:
    arr=np.asarray(x,dtype=float)
    if arr.ndim!=2 or arr.shape!=(PHASE_BARS,arr.shape[1]) or arr.shape[1] not in COUNTS or not np.isfinite(arr).all():
        raise ValueError("invalid synthetic candidate score panel")
    return arr


def tune_select(tune_scores: np.ndarray) -> int:
    """Honest selector accepts only tuning rows, fixed first-index tie break."""
    return int(np.argmax(_panel(tune_scores).mean(axis=0)))


def repeated_peek(holdout_scores: np.ndarray) -> tuple[int,int,float]:
    """Deliberately invalid best-of-candidates and four cumulative looks."""
    x=_panel(holdout_scores)
    means=np.stack([x[:look].mean(axis=0) for look in LOOKS])
    look_idx,candidate=np.unravel_index(np.argmax(means),means.shape)
    return int(candidate),LOOKS[look_idx],float(means[look_idx,candidate])


def audit_panel(paths: dict,truth: np.ndarray) -> dict:
    """All protocols use the same candidate panel and independent final witness."""
    if set(paths)!=set(PHASES):
        raise ValueError("all fixed phases required")
    phases={k:_panel(v) for k,v in paths.items()}
    if not all(v.shape[1]==len(truth) for v in phases.values()) or not np.isfinite(truth).all():
        raise ValueError("candidate truth mismatch")
    means={k:v.mean(axis=0) for k,v in phases.items()}
    honest=tune_select(phases["tune"])
    test=int(np.argmax(means["test"]))
    holdout=int(np.argmax(means["holdout"]))
    peek,look,peak=repeated_peek(phases["holdout"])
    selections={
        "honest_tune":(honest,"test",PHASE_BARS,float(means["test"][honest])),
        "invalid_test_selected":(test,"test",PHASE_BARS,float(means["test"][test])),
        "invalid_holdout_reselected":(holdout,"holdout",PHASE_BARS,float(means["holdout"][holdout])),
        "invalid_repeated_peeks":(peek,"holdout",look,peak),
    }
    out={}
    for arm,(candidate,reported_phase,bars,reported) in selections.items():
        true=float(truth[candidate])
        witness=float(means["witness"][candidate])
        out[arm]={
            "candidate":candidate,"true_effect":true,"reported_phase":reported_phase,
            "reported_bars":bars,"reported_score":reported,
            "tune_score":float(means["tune"][candidate]),"test_score":float(means["test"][candidate]),
            "holdout_score":float(means["holdout"][candidate]),"witness_score":witness,
            "optimism_vs_truth":reported-true,"optimism_vs_witness":reported-witness,
            "selection_regret":float(np.max(truth)-true),"selected_planted":bool(true>0),
            "apparent_skill":bool(reported>APPARENT_SKILL_THRESHOLD),
            "reported_positive_witness_nonpositive":bool(reported>0 and witness<=0),
            "invalid_selection_protocol":arm!="honest_tune",
        }
    return out


def _rate(events: list[bool]) -> dict:
    k=sum(events)
    n=len(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def _mean_interval(values) -> dict:
    x=np.asarray(values,dtype=float)
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return {"mean":center,"mc_ci_low":center-half,"mc_ci_high":center+half,"replicates":len(x)}


def _summarize(rows: list[dict],pattern: str) -> dict:
    fields=("true_effect","reported_score","tune_score","test_score","holdout_score","witness_score",
            "optimism_vs_truth","optimism_vs_witness","selection_regret")
    out={field:_mean_interval([r[field] for r in rows]) for field in fields}
    out["apparent_skill_rate"]=_rate([r["apparent_skill"] for r in rows])
    out["reported_positive_witness_nonpositive"]=_rate([r["reported_positive_witness_nonpositive"] for r in rows])
    out["null_false_apparent_skill_rate"]=out["apparent_skill_rate"] if pattern=="null" else None
    out["selected_planted_rate"]=_rate([r["selected_planted"] for r in rows]) if pattern=="planted" else None
    return out


def run_selection_optimism() -> dict:
    """All 12 fixed cells; panel is the Monte Carlo unit, never candidate or look."""
    cells=[]
    stored={}
    for count in COUNTS:
        for corr in CORRELATIONS:
            for pattern in PATTERNS:
                rows={arm:[] for arm in ARMS}
                hashes=[]
                for replicate in range(REPLICATES):
                    paths,truth=generate_paths(count,corr,pattern,replicate)
                    hashes.append(hashlib.sha256(b"".join(np.asarray(paths[p],dtype="<f8").tobytes() for p in PHASES)).hexdigest())
                    result=audit_panel(paths,truth)
                    for arm in ARMS:
                        rows[arm].append(result[arm])
                stored[count,corr,pattern]=rows
                paired={}
                for arm in ARMS[1:]:
                    paired[arm]={
                        "optimism_vs_witness_delta_from_honest":_mean_interval([
                            a["optimism_vs_witness"]-b["optimism_vs_witness"] for a,b in zip(rows[arm],rows["honest_tune"],strict=True)]),
                        "selection_regret_delta_from_honest":_mean_interval([
                            a["selection_regret"]-b["selection_regret"] for a,b in zip(rows[arm],rows["honest_tune"],strict=True)]),
                    }
                cells.append({"candidate_count":count,"correlation":corr,"pattern":pattern,
                              "input_sequence_sha256":_digest(hashes),
                              "arms":{arm:_summarize(rows[arm],pattern) for arm in ARMS},
                              "paired_protocol_differences":paired,
                              "invalid_look_counts":{str(look):sum(r["reported_bars"]==look for r in rows["invalid_repeated_peeks"]) for look in LOOKS}})
    # Family-size effects on identical stochastic candidate prefixes, paired by
    # simulation panel. No inference pools candidates or cumulative views.
    search=[]
    for corr in CORRELATIONS:
        for pattern in PATTERNS:
            for count in COUNTS[1:]:
                for arm in ARMS:
                    small=stored[COUNTS[0],corr,pattern][arm]
                    large=stored[count,corr,pattern][arm]
                    search.append({"correlation":corr,"pattern":pattern,"candidate_count":count,"reference_count":COUNTS[0],
                                   "arm":arm,"paired_optimism_vs_witness_delta":_mean_interval([
                                       a["optimism_vs_witness"]-b["optimism_vs_witness"] for a,b in zip(large,small,strict=True)])})
    source=Path(__file__)
    source_hashes={name:hashlib.sha256((source.parent/name).read_bytes()).hexdigest()
                   for name in ("selection_optimism.py","robustness.py")}
    body={"schema":SCHEMA,"scope":"synthetic_controlled_selection_not_market_or_registered_evidence",
          "config":{"candidate_counts":list(COUNTS),"correlations":list(CORRELATIONS),"patterns":list(PATTERNS),
                    "replicates":REPLICATES,"base_seed":BASE_SEED,"ar":AR,"planted_effect":EFFECT,
                    "phase_bars":PHASE_BARS,"gap_bars":GAP,"phase_schedule":schedule(),
                    "invalid_cumulative_looks":list(LOOKS),"apparent_skill_threshold":APPARENT_SKILL_THRESHOLD,
                    "arms":list(ARMS)},
          "source_sha256":_digest(source_hashes),
          "cells":cells,"paired_search_inflation":search,
          "note":"Independent simulation panels are the MC units. Candidate prefixes, correlation settings and effect patterns use common random numbers; repeated looks are dependent. Intervals are Monte Carlo estimates, not prospective or familywise error claims."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_selection_receipt(receipt: dict) -> bool:
    """Validate canonical checksum and fixed-grid cardinality."""
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(k,c,p) for k in COUNTS for c in CORRELATIONS for p in PATTERNS}
        actual={(r["candidate_count"],r["correlation"],r["pattern"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected) and all(set(r["arms"])==set(ARMS) for r in receipt["cells"])
    except (KeyError,TypeError,ValueError):
        return False
