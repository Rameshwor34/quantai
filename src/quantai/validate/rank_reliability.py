"""Synthetic cross-sectional ranking reliability and neutral constrained utility.

Known next-bar conditional means, fixed pre-issued score arms, no fitted model
or trading recommendation. Dates are the resampling unit; constant ranks are
undefined rather than silently set to zero; ties receive fractional weights.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, t

from quantai.validate.bootstrap import circular_block_index_matrix

SCHEMA="synthetic_rank_reliability_v1"
REGIMES={"null":(0.,0.),"within_signal":(.015,0.),"group_only":(0.,.02)}
ARMS=("within_factor","group_factor","combined")
POLICIES=("global","group_neutral")
N_DATES=96
GROUPS=4
PER_GROUP=12
N_ASSETS=GROUPS*PER_GROUP
REPLICATES=32
BASE_SEED=1847
TAIL_FRACTION=.25
BLOCK_LENGTHS=(4,12)
BOOT_DRAWS=199


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_panel(regime: str,replicate: int) -> dict:
    """Causal pre-issued factors, next-bar outcomes, common/sector AR shocks."""
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen rank study cell")
    rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate]))
    latent=rng.normal(size=(N_DATES,GROUPS,PER_GROUP))
    latent-=latent.mean(axis=-1,keepdims=True)
    within=latent.reshape(N_DATES,N_ASSETS)
    group_factor=rng.normal(size=(N_DATES,GROUPS))
    group_factor-=group_factor.mean(axis=1,keepdims=True)
    group=np.repeat(group_factor,PER_GROUP,axis=1)
    beta_w,beta_g=REGIMES[regime]
    mu=beta_w*within+beta_g*group
    innovations=rng.normal(size=(N_DATES,GROUPS+1))
    shock=np.empty_like(innovations)
    shock[0]=innovations[0]
    for i in range(1,N_DATES):
        shock[i]=.5*shock[i-1]+np.sqrt(.75)*innovations[i]
    returns=mu+.01*shock[:,0,None]+.012*np.repeat(shock[:,1:],PER_GROUP,axis=1)+.02*rng.normal(size=mu.shape)
    issue=np.arange(N_DATES,dtype=int)
    return {"issue":issue,"target":issue+1,"groups":np.repeat(np.arange(GROUPS),PER_GROUP),
            "expected_return":mu,"realized_return":returns,
            "scores":{"within_factor":within,"group_factor":group,"combined":within+group}}


def validate_panel(panel: dict) -> None:
    issue,target=np.asarray(panel["issue"]),np.asarray(panel["target"])
    if issue.ndim!=1 or not np.issubdtype(issue.dtype,np.integer) or not len(issue) or not np.array_equal(target,issue+1) or not (np.diff(issue)>0).all():
        raise ValueError("unique ordered issues and exact next-bar targets required")
    groups=np.asarray(panel["groups"])
    if groups.shape!=(N_ASSETS,) or not np.array_equal(np.unique(groups),np.arange(GROUPS)) or any((groups==g).sum()!=PER_GROUP for g in range(GROUPS)):
        raise ValueError("fixed complete group membership required")
    if set(panel["scores"])!=set(ARMS):
        raise ValueError("fixed score arms required")
    for x in [panel["expected_return"],panel["realized_return"],*panel["scores"].values()]:
        a=np.asarray(x,dtype=float)
        if a.shape!=(len(issue),N_ASSETS) or not np.isfinite(a).all():
            raise ValueError("unaligned or nonfinite panel values")


def daily_spearman(scores: np.ndarray,returns: np.ndarray) -> np.ndarray:
    """Tie-aware per-date rank correlation; constant rows are undefined."""
    s,r=np.asarray(scores,dtype=float),np.asarray(returns,dtype=float)
    if s.ndim!=2 or r.shape!=s.shape or s.shape[1]<2 or not np.isfinite(s).all() or not np.isfinite(r).all():
        raise ValueError("finite aligned cross-sectional matrices required")
    a,b=rankdata(s,axis=1,method="average"),rankdata(r,axis=1,method="average")
    a-=a.mean(axis=1,keepdims=True)
    b-=b.mean(axis=1,keepdims=True)
    denom=np.sqrt((a*a).sum(axis=1)*(b*b).sum(axis=1))
    return np.divide((a*b).sum(axis=1),denom,out=np.full(len(s),np.nan),where=denom>0)


def group_rank_ic(scores: np.ndarray,returns: np.ndarray,groups: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    """Equal group average only over defined group correlations, with counts."""
    scores,returns,groups=np.asarray(scores,dtype=float),np.asarray(returns,dtype=float),np.asarray(groups)
    if scores.ndim!=2 or scores.shape!=returns.shape or groups.shape!=(scores.shape[1],) or not len(groups):
        raise ValueError("group rank inputs must be aligned")
    vals=np.stack([daily_spearman(scores[:,groups==g],returns[:,groups==g]) for g in np.unique(groups)],axis=1)
    count=np.isfinite(vals).sum(axis=1)
    return np.divide(np.nansum(vals,axis=1),count,out=np.full(len(vals),np.nan),where=count>0),count


def _fractional_tail(scores: np.ndarray,k: int,top: bool) -> np.ndarray:
    x=scores if top else -scores
    cutoff=np.partition(x,x.shape[1]-k,axis=1)[:,x.shape[1]-k,None]
    strict=x>cutoff
    tied=x==cutoff
    remaining=k-strict.sum(axis=1,keepdims=True)
    return (strict.astype(float)+tied*(remaining/tied.sum(axis=1,keepdims=True)))/k


def fractional_long_short(scores: np.ndarray,groups: np.ndarray | None=None) -> np.ndarray:
    """Fractional boundary ties, fixed 25% each leg; no arbitrary asset ordering.

    If scores tie across both tails, offsetting allocations cancel. Group-neutral
    gives each group equal sleeve budget, leaving all-tied group budgets unused.
    """
    x=np.asarray(scores,dtype=float)
    if x.ndim!=2 or x.shape[1]<4 or not np.isfinite(x).all():
        raise ValueError("valid score matrix required")
    if groups is None:
        k=max(1,int(x.shape[1]*TAIL_FRACTION))
        return .5*(_fractional_tail(x,k,True)-_fractional_tail(x,k,False))
    groups=np.asarray(groups)
    if groups.shape!=(x.shape[1],):
        raise ValueError("group labels not aligned")
    unique=np.unique(groups)
    w=np.zeros_like(x)
    for g in unique:
        mask=groups==g
        w[:,mask]=fractional_long_short(x[:,mask])/len(unique)
    return w


def issue_weights(panel: dict,arm: str,policy: str) -> np.ndarray:
    """Weight construction uses only the issued score and group labels."""
    if arm not in ARMS or policy not in POLICIES:
        raise ValueError("unknown frozen score policy")
    return fractional_long_short(panel["scores"][arm],panel["groups"] if policy=="group_neutral" else None)


def _defined_mean(x: np.ndarray) -> float | None:
    finite=x[np.isfinite(x)]
    return float(finite.mean()) if len(finite) else None


def block_interval(x: np.ndarray,indices: np.ndarray) -> dict:
    """Resample the shared date indices; retain undefined rank cases explicitly."""
    x=np.asarray(x,dtype=float)
    indices=np.asarray(indices)
    if (x.ndim!=1 or indices.ndim!=2 or not len(indices) or indices.shape[1]!=len(x)
            or not np.issubdtype(indices.dtype,np.integer) or (indices<0).any() or (indices>=len(x)).any() or np.isinf(x).any()):
        raise ValueError("invalid synchronous date resampling input")
    values=x[indices]
    counts=np.isfinite(values).sum(axis=1)
    means=np.divide(np.nansum(values,axis=1),counts,out=np.full(len(counts),np.nan),where=counts>0)
    valid=means[np.isfinite(means)]
    return {"defined_dates":int(np.isfinite(x).sum()),"estimate":_defined_mean(x),
            "valid_draws":len(valid),"ci_low":float(np.quantile(valid,.025)) if len(valid) else None,
            "ci_high":float(np.quantile(valid,.975)) if len(valid) else None}


def evaluate_panel(regime: str,replicate: int) -> dict:
    panel=generate_panel(regime,replicate)
    validate_panel(panel)
    mu,y,g=panel["expected_return"],panel["realized_return"],panel["groups"]
    # Same dates for ALL arms, rank types and spread comparisons.
    indices={str(bl):circular_block_index_matrix(N_DATES,bl,BOOT_DRAWS,
                np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,bl]))) for bl in BLOCK_LENGTHS}
    oracle={p:fractional_long_short(mu,g if p=="group_neutral" else None) for p in POLICIES}
    results={}
    for arm in ARMS:
        score=panel["scores"][arm]
        global_ic=daily_spearman(score,y)
        within_ic,group_count=group_rank_ic(score,y,g)
        row={
            "global_ic":_defined_mean(global_ic),"within_ic":_defined_mean(within_ic),
            "defined_global_dates":int(np.isfinite(global_ic).sum()),"defined_within_dates":int(np.isfinite(within_ic).sum()),
            "defined_group_date_pairs":int(group_count.sum()),
            "rank_intervals":{bl:{"global":block_interval(global_ic,ix),"within":block_interval(within_ic,ix)} for bl,ix in indices.items()},
            "policies":{},
        }
        for policy in POLICIES:
            w=issue_weights(panel,arm,policy)
            o=oracle[policy]
            expected=(w*mu).sum(axis=1)
            realized=(w*y).sum(axis=1)
            oracle_mean=(o*mu).sum(axis=1)
            gross=np.abs(w).sum(axis=1)
            row["policies"][policy]={
                "expected_mean_spread":float(expected.mean()),"realized_mean_spread":float(realized.mean()),
                "oracle_expected_mean_spread":float(oracle_mean.mean()),"expected_regret":float((oracle_mean-expected).mean()),
                "mean_gross_exposure":float(gross.mean()),"zero_exposure_dates":int((gross<1e-14).sum()),
                "max_absolute_net_exposure":float(np.abs(w.sum(axis=1)).max()),
                "max_absolute_group_net":float(max(np.abs(w[:,g==k].sum(axis=1)).max() for k in np.unique(g))),
                "realized_spread_intervals":{bl:block_interval(realized,ix) for bl,ix in indices.items()},
            }
        results[arm]=row
    raw=b"".join(np.asarray(v,dtype="<f8").tobytes() for v in (mu,y,*panel["scores"].values()))
    return {"input_sha256":hashlib.sha256(raw).hexdigest(),"arms":results}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":center,"mc_ci_low":center-half if half is not None else None,
            "mc_ci_high":center+half if half is not None else None,"defined_panels":len(x)}


def _block_summary(rows: list[dict]) -> dict:
    return {"mean_lower":_mean_interval([r["ci_low"] for r in rows]),
            "mean_upper":_mean_interval([r["ci_high"] for r in rows]),
            "mean_defined_dates":float(np.mean([r["defined_dates"] for r in rows])),
            "mean_valid_draws":float(np.mean([r["valid_draws"] for r in rows]))}


def run_rank_reliability() -> dict:
    cells=[]
    for regime in REGIMES:
        panels=[evaluate_panel(regime,r) for r in range(REPLICATES)]
        arms={}
        for arm in ARMS:
            rows=[p["arms"][arm] for p in panels]
            row={k:_mean_interval([r[k] for r in rows]) for k in ("global_ic","within_ic","defined_global_dates","defined_within_dates","defined_group_date_pairs")}
            row["rank_block_intervals"]={str(bl):{kind:_block_summary([r["rank_intervals"][str(bl)][kind] for r in rows])
                                                  for kind in ("global","within")} for bl in BLOCK_LENGTHS}
            row["policies"]={}
            for policy in POLICIES:
                ps=[r["policies"][policy] for r in rows]
                row["policies"][policy]={k:_mean_interval([r[k] for r in ps]) for k in
                    ("expected_mean_spread","realized_mean_spread","oracle_expected_mean_spread","expected_regret",
                     "mean_gross_exposure","zero_exposure_dates","max_absolute_net_exposure","max_absolute_group_net")}
                row["policies"][policy]["realized_spread_block_intervals"]={str(bl):_block_summary([
                    p["realized_spread_intervals"][str(bl)] for p in ps]) for bl in BLOCK_LENGTHS}
            arms[arm]=row
        cells.append({"regime":regime,"true_coefficients":list(REGIMES[regime]),
                      "input_sequence_sha256":_digest([p["input_sha256"] for p in panels]),"arms":arms})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_rank_reliability_not_market_or_registered_evidence",
          "config":{"regimes":{k:list(v) for k,v in REGIMES.items()},"arms":list(ARMS),"policies":list(POLICIES),
                    "dates":N_DATES,"groups":GROUPS,"assets_per_group":PER_GROUP,"replicates":REPLICATES,
                    "tail_fraction":TAIL_FRACTION,"block_lengths":list(BLOCK_LENGTHS),"bootstrap_draws":BOOT_DRAWS,"base_seed":BASE_SEED},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                  for name in ("rank_reliability.py","bootstrap.py")}),
          "cells":cells,"note":"Calendar-date synchronous block intervals per panel, MC mean intervals across independent seed panels. Undefined rank correlations not zero-imputed, all-tied group sleeves idle. Known-mean oracle is diagnostic only, no costs or investment recommendation."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_rank_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["arms"])==set(ARMS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
