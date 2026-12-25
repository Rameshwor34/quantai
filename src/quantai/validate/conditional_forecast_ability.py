"""Synthetic conditional forecast ability witness under opposing regime effects.

Generic HAC moment Wald inference is approximate, not a claim of implementing
an exact named test or valid market inference. State is known at issue time;
loss differential is benchmark minus candidate. No registered data or holdout.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import chi2, t

from quantai.validate.bootstrap import circular_block_index_matrix
from quantai.validate.dm import diebold_mariano
from quantai.validate.robustness import holm_adjust, monte_carlo_tail_interval

SCHEMA="synthetic_conditional_forecast_ability_v1"
SCENARIOS={"null":(0.,0.),"uniform_advantage":(.25,0.),"opposing_regimes":(0.,.35)}
HORIZONS=(1,4)
N=256
HOLDOUT_START=128
EMBARGO=2
REPLICATES=64
PERSISTENCE=.8
BASE_SEED=1887
BLOCK_LENGTHS=(4,12)
BOOT_DRAWS=199
ALPHA=.05


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_panel(scenario: str,h: int,replicate: int) -> dict:
    """Known stationary symmetric state at issue; overlapping Gaussian noise."""
    if scenario not in SCENARIOS or h not in HORIZONS or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen conditional design cell")
    rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,h,replicate]))
    uniforms=rng.random(N)
    state=np.empty(N,dtype=int)
    state[0]=1 if uniforms[0]<.5 else -1
    for i in range(1,N):
        state[i]=state[i-1] if uniforms[i]<PERSISTENCE else -state[i-1]
    innovations=rng.normal(size=N+h-1)
    noise=np.lib.stride_tricks.sliding_window_view(innovations,h).sum(axis=1)/np.sqrt(h)
    mu,beta=SCENARIOS[scenario]
    expected=mu+beta*state
    d=expected+noise
    issue=np.arange(N,dtype=int)
    return {"issue":issue,"target":issue+h,"state":state,"difference":d,"expected_difference":expected}


def validate_panel(panel: dict,h: int) -> None:
    issue,target,state=map(np.asarray,(panel["issue"],panel["target"],panel["state"]))
    d,expected=map(lambda x:np.asarray(x,dtype=float),(panel["difference"],panel["expected_difference"]))
    if (h not in HORIZONS or issue.ndim!=1 or not np.issubdtype(issue.dtype,np.integer) or not len(issue)
            or not (np.diff(issue)>0).all() or not np.array_equal(target,issue+h)
            or state.shape!=issue.shape or not np.isin(state,[-1,1]).all()
            or d.shape!=issue.shape or expected.shape!=issue.shape or not np.isfinite(d).all() or not np.isfinite(expected).all()):
        raise ValueError("invalid issue-time state, target horizon or loss alignment")


def positive_errors(d: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    """Squared benchmark minus candidate errors equal the given differential."""
    d=np.asarray(d,dtype=float)
    if d.ndim!=1 or not len(d) or not np.isfinite(d).all():
        raise ValueError("invalid loss differential")
    return np.sqrt(1+np.maximum(-d,0)),np.sqrt(1+np.maximum(d,0))


def hac_covariance(values: np.ndarray,lag: int) -> np.ndarray:
    """Bartlett HAC long-run covariance of aligned chronological moment rows."""
    x=np.asarray(values,dtype=float)
    if x.ndim!=2 or len(x)<3 or not np.isfinite(x).all() or isinstance(lag,bool) or not isinstance(lag,(int,np.integer)) or not 0<=lag<len(x):
        raise ValueError("invalid moment matrix or HAC lag")
    centered=x-x.mean(axis=0)
    cov=centered.T@centered/len(x)
    for k in range(1,lag+1):
        gamma=centered[k:].T@centered[:-k]/len(x)
        cov+=(1-k/(lag+1))*(gamma+gamma.T)
    cov=(cov+cov.T)/2
    eig=np.linalg.eigvalsh(cov)
    if eig.min() <= max(1e-12,1e-12*eig.max()):
        raise ValueError("rank-deficient or nonpositive HAC covariance")
    return cov


def conditional_moment_test(d: np.ndarray,state: np.ndarray,h: int) -> dict:
    """Generic HAC Wald statistic for E[d]=E[state*d]=0 (approximate chi-square)."""
    d,state=np.asarray(d,dtype=float),np.asarray(state)
    if d.ndim!=1 or state.shape!=d.shape or not np.isfinite(d).all() or not np.isin(state,[-1,1]).all() or h not in HORIZONS:
        raise ValueError("invalid issue-time conditional moment input")
    if len(np.unique(state))!=2:
        raise ValueError("both issue-time states required")
    moments=np.column_stack([d,state*d])
    lag=max(h-1,int(np.floor(4*(len(d)/100)**(2/9))))
    cov=hac_covariance(moments,lag)
    m=moments.mean(axis=0)
    statistic=float(len(d)*(m@np.linalg.solve(cov,m)))
    candidate,benchmark=positive_errors(d)
    dm=diebold_mariano(candidate,benchmark,h=h,two_sided=True)
    return {"unconditional_dm_p":dm.p_two_sided,"unconditional_mean":float(d.mean()),
            "conditional_wald":statistic,"conditional_p":float(chi2.sf(statistic,df=2)),
            "moment_estimates":m.tolist(),"hac_lag":lag}


def _state_means(d: np.ndarray,state: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    # Last dimension indexes the two issue-time states, first optional batch draws.
    means=[]
    counts=[]
    for g in (-1,1):
        group=state==g
        count=group.sum(axis=-1)
        val=np.divide((d*group).sum(axis=-1),count,out=np.full(np.shape(count),np.nan,dtype=float),where=count>0)
        means.append(val)
        counts.append(count)
    return np.stack(means,axis=-1),np.stack(counts,axis=-1)


def state_block_inference(d: np.ndarray,state: np.ndarray,block: int,seed: int) -> dict:
    """Paired synchronous circular-date bootstrap, fixed two-state Holm family."""
    d,state=np.asarray(d,dtype=float),np.asarray(state)
    if (d.ndim!=1 or state.shape!=d.shape or not np.isfinite(d).all()
            or not np.isin(state,[-1,1]).all() or block not in BLOCK_LENGTHS or len(d)<=block):
        raise ValueError("invalid state-bootstrap inputs")
    obs,counts=_state_means(d,state)
    # Tiny strata are explicitly undefined; no silent zero replacement.
    if (counts<8).any():
        return {"counts":counts.tolist(),"defined":False,"valid_draws":0,"states":None}
    ix=circular_block_index_matrix(len(d),block,BOOT_DRAWS,np.random.default_rng(seed))
    values,draw_counts=_state_means(d[ix],state[ix])
    valid=(draw_counts>=2).all(axis=1)&np.isfinite(values).all(axis=1)
    values=values[valid]
    if not len(values):
        return {"counts":counts.tolist(),"defined":False,"valid_draws":0,"states":None}
    p=((np.abs(values-obs)>=np.abs(obs)).sum(axis=0)+1)/(len(values)+1)
    adjusted=holm_adjust(p)
    rows=[{"state":g,"mean":float(obs[j]),"ci_low":float(np.quantile(values[:,j],.025)),
           "ci_high":float(np.quantile(values[:,j],.975)),"null_centered_p":float(p[j]),"holm_p":float(adjusted[j])}
          for j,g in enumerate((-1,1))]
    return {"counts":counts.tolist(),"defined":True,"valid_draws":len(values),"states":rows}


def heldout_split(h: int) -> tuple[np.ndarray,np.ndarray]:
    """Train labels end strictly before heldout issue start, with embargo."""
    if h not in HORIZONS:
        raise ValueError("unknown horizon")
    return np.arange(HOLDOUT_START-h-EMBARGO),np.arange(HOLDOUT_START,N-h)


def fit_selector(d: np.ndarray,state: np.ndarray,training: np.ndarray,h: int) -> dict:
    """Fit both global and issue-state-specific selector on legal training rows."""
    d,state,training=np.asarray(d,dtype=float),np.asarray(state),np.asarray(training)
    if (d.ndim!=1 or state.shape!=d.shape or not np.isfinite(d).all() or not np.isin(state,[-1,1]).all()
            or training.ndim!=1 or not np.issubdtype(training.dtype,np.integer) or not len(training)
            or not np.array_equal(training,heldout_split(h)[0])):
        raise ValueError("fixed legal training rows required")
    if training[-1]+h+EMBARGO>=HOLDOUT_START or training[-1]>=len(d):
        raise ValueError("training label touches heldout boundary")
    means,counts=_state_means(d[training],state[training])
    global_choice=bool(d[training].mean()>0)
    choices={str(g):bool(means[j]>0) if counts[j]>=8 else global_choice for j,g in enumerate((-1,1))}
    return {"global_candidate":global_choice,"state_candidate":choices,"state_counts":counts.tolist(),
            "train_label_end":int(training[-1]+h),"test_issue_start":HOLDOUT_START}


def heldout_selector(panel: dict,h: int) -> dict:
    validate_panel(panel,h)
    train,test=heldout_split(h)
    d,state,truth=panel["difference"],panel["state"],panel["expected_difference"]
    fit=fit_selector(d,state,train,h)
    global_candidate=np.full(len(test),fit["global_candidate"],dtype=bool)
    conditional=np.array([fit["state_candidate"][str(v)] for v in state[test]],dtype=bool)
    # Candidate loss = 1+max(-d,0), benchmark = 1+max(d,0).
    # The known expectation of their *difference* suffices for oracle regret.
    candidate,benchmark=positive_errors(d[test])
    losses={}
    for name,choice in (("global",global_candidate),("conditional",conditional)):
        loss=np.where(choice,candidate**2,benchmark**2)
        regret=np.where(choice,np.maximum(-truth[test],0),np.maximum(truth[test],0))
        losses[name]={"observed_mean_loss":float(loss.mean()),"known_oracle_regret":float(regret.mean()),
                      "candidate_fraction":float(choice.mean())}
    return {"fit":fit,"test_observations":len(test),"test_label_end":int(test[-1]+h),
            "losses":losses,"conditional_minus_global_loss":losses["conditional"]["observed_mean_loss"]-losses["global"]["observed_mean_loss"],
            "conditional_minus_global_oracle_regret":losses["conditional"]["known_oracle_regret"]-losses["global"]["known_oracle_regret"]}


def _rate(events: list[bool]) -> dict:
    n=len(events)
    k=sum(events)
    if not n:
        return {"count":0,"replicates":0,"rate":None,"mc_ci_low":None,"mc_ci_high":None}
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


def run_conditional_study() -> dict:
    cells=[]
    for scenario in SCENARIOS:
        for h in HORIZONS:
            records=[]
            hashes=[]
            for replicate in range(REPLICATES):
                panel=generate_panel(scenario,h,replicate)
                validate_panel(panel,h)
                d,state=panel["difference"],panel["state"]
                tests=conditional_moment_test(d,state,h)
                blocks={str(bl):state_block_inference(d,state,bl,BASE_SEED+replicate) for bl in BLOCK_LENGTHS}
                selector=heldout_selector(panel,h)
                records.append({"tests":tests,"blocks":blocks,"selector":selector})
                hashes.append(hashlib.sha256(np.asarray(state,dtype="<f8").tobytes()+np.asarray(d,dtype="<f8").tobytes()).hexdigest())
            block_summary={}
            for bl in BLOCK_LENGTHS:
                valid=[r["blocks"][str(bl)] for r in records if r["blocks"][str(bl)]["defined"]]
                block_summary[str(bl)]={"defined_panels":len(valid),"any_holm_rejection":_rate([
                    any(s["holm_p"]<=ALPHA for s in r["states"]) for r in valid]),
                    "states":{str(g):{"mean_estimate":_mean_interval([r["states"][j]["mean"] for r in valid]),
                                      "mean_ci_low":_mean_interval([r["states"][j]["ci_low"] for r in valid]),
                                      "mean_ci_high":_mean_interval([r["states"][j]["ci_high"] for r in valid]),
                                      "holm_rejection":_rate([r["states"][j]["holm_p"]<=ALPHA for r in valid])}
                              for j,g in enumerate((-1,1))}}
            cells.append({"scenario":scenario,"horizon":h,"true_moments":list(SCENARIOS[scenario]),"input_sequence_sha256":_digest(hashes),
                "unconditional_dm_rejection":_rate([r["tests"]["unconditional_dm_p"]<=ALPHA for r in records]),
                "conditional_wald_rejection":_rate([r["tests"]["conditional_p"]<=ALPHA for r in records]),
                "conditional_only_rejection":_rate([r["tests"]["conditional_p"]<=ALPHA and r["tests"]["unconditional_dm_p"]>ALPHA for r in records]),
                "moment_estimates":[_mean_interval([r["tests"]["moment_estimates"][j] for r in records]) for j in range(2)],
                "state_block_inference":block_summary,
                "heldout_selector":{"conditional_minus_global_loss":_mean_interval([r["selector"]["conditional_minus_global_loss"] for r in records]),
                    "conditional_minus_global_oracle_regret":_mean_interval([r["selector"]["conditional_minus_global_oracle_regret"] for r in records]),
                    "conditional_lower_loss_rate":_rate([r["selector"]["conditional_minus_global_loss"]<0 for r in records]),
                    "test_observations_per_panel":records[0]["selector"]["test_observations"]}})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_conditional_forecast_ability_not_market_or_registered_evidence",
          "config":{"scenarios":{k:list(v) for k,v in SCENARIOS.items()},"horizons":list(HORIZONS),"n_issues":N,
                    "holdout_start":HOLDOUT_START,"embargo":EMBARGO,"replicates":REPLICATES,"state_persistence":PERSISTENCE,
                    "block_lengths":list(BLOCK_LENGTHS),"bootstrap_draws":BOOT_DRAWS,"alpha":ALPHA,"base_seed":BASE_SEED},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                  for name in ("conditional_forecast_ability.py","dm.py","spa.py","bootstrap.py","robustness.py")}),
          "cells":cells,"note":"Generic conditional HAC/Wald chi-square and block inference are approximate under serial dependence, not exact named tests. Per-cell MC intervals, common random numbers across scenarios, independent seed panels within cell; synthetic selector only, no registered holdout."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_conditional_receipt(receipt: dict) -> bool:
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(s,h) for s in SCENARIOS for h in HORIZONS}
        actual={(r["scenario"],r["horizon"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected)
    except (ValueError,TypeError,KeyError):
        return False
