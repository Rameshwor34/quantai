"""Training-only minimax empirical ES allocation under finite stress scenarios.

A small, fixed ambiguity set is a research sensitivity device, not a guarantee
against future losses. All observations are simple return fractions. No
investment advice, live trading, or registered analysis is represented.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

from quantai.portfolio._inputs import aligned_weights, finite_returns, positive_integer
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import (
    AllocationPlan,
    allocation_oos_summary,
    concentration_diagnostics,
    replay_allocation,
    variance_contribution,
)
from quantai.portfolio.cvar import _validate
from quantai.portfolio.forecast import historical_loss_tail

ROBUST_PROTOCOL = {
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"bounds":[0.,.4],"stress_fraction":.20,"block_len":10,
    "scenario_seed":42,"bootstrap_replicates":2,"costs_bps":[0.,10.,25.],
    "comparison_bootstrap_block_lengths":[5,10,20],"comparison_draws":500,
    "comparison_seed":42,
}


def empirical_stress_reweight(training: pd.DataFrame, *, stress_fraction: float) -> pd.DataFrame:
    """Duplicate the worst prior equal-capital rows; not event probabilities."""
    x = finite_returns(training, min_rows=3)
    if not np.isfinite(stress_fraction) or not 0 < stress_fraction < 1:
        raise ValueError("stress fraction must be in (0,1)")
    if (x.to_numpy() < -1).any():
        raise ValueError("asset simple returns cannot be below -100%")
    worst = np.argsort(x.mean(axis=1).to_numpy(), kind="stable")[:math.ceil(stress_fraction*len(x))]
    return pd.concat([x, x.iloc[worst]], ignore_index=True)


def training_scenarios(
    training: pd.DataFrame, *, block_len: int=10, seed: int=42,
    stress_fraction: float=.20, bootstrap_replicates: int=2,
) -> dict[str,pd.DataFrame]:
    """Original history, circular joint-row block resamples, and tail reweighting.

    Stress duplicates the worst fraction of training rows ranked by equal-weight
    return, preserving cross-asset contemporaneous dependence and observed
    support. It represents a hypothesized reweighting, not a calibrated event
    probability. No independent asset shuffles or future values are used.
    """
    x=finite_returns(training,min_rows=3)
    n=len(x)
    block_len=positive_integer(block_len,"block length")
    reps=positive_integer(bootstrap_replicates,"bootstrap replicates")
    if block_len>=n or not np.isfinite(stress_fraction) or not 0<stress_fraction<1:
        raise ValueError("scenario block length must be shorter than training; stress fraction in (0,1)")
    if (x.to_numpy()<-1).any():
        raise ValueError("asset simple returns cannot be below -100%")
    out={"historical":x.reset_index(drop=True)}
    rng=np.random.default_rng(seed)
    for k in range(reps):
        starts=rng.integers(0,n,size=math.ceil(n/block_len))
        idx=((starts[:,None]+np.arange(block_len))%n).ravel()[:n]
        out[f"joint_block_{k+1}"]=x.iloc[idx].reset_index(drop=True)
    out["empirical_stress_reweight"]=empirical_stress_reweight(x,stress_fraction=stress_fraction)
    return out


def scenario_es(weights: pd.Series, scenarios: dict[str,pd.DataFrame], *, alpha: float) -> dict[str,float]:
    """Independent signed historical ES, integrating exact fractional tail mass."""
    if not scenarios:
        raise ValueError("scenario family must be nonempty")
    values={}
    for name,frame in scenarios.items():
        x=finite_returns(frame)
        w=aligned_weights(weights,x.columns)
        values[name]=historical_loss_tail(x.to_numpy()@w,alpha)[1]
    return values


def minimax_es_weights(
    scenarios: dict[str,pd.DataFrame], *, alpha: float=.95, bounds=(0.,1.),
) -> tuple[pd.Series,dict]:
    """LP min t s.t. t >= z_j + sum(u_j)/((1-alpha)*n_j), u_j>=-r_j*w-z_j.

    Each scenario gets its own VaR threshold z. HiGHS is local/open-source.
    Solver success alone is insufficient: independently recompute all scenario
    ES values and check primal feasibility and objective agreement. Signed ES
    may be negative in all-gain data; no clipping to zero.
    """
    if not scenarios:
        raise ValueError("scenario family must be nonempty")
    first=finite_returns(next(iter(scenarios.values())))
    assets=first.columns
    n=len(assets)
    lo,hi=_validate(alpha,bounds,n)
    if lo<0:
        raise ValueError("long-only bounds required")
    arrays=[]
    for frame in scenarios.values():
        x=finite_returns(frame)
        if not x.columns.equals(assets):
            raise ValueError("scenario assets must match exactly and in order")
        if (x.to_numpy()<-1).any():
            raise ValueError("scenario simple returns cannot be below -100%")
        arrays.append(x.to_numpy())
    # Variables w[0:n], t[n], then per-scenario z and nonnegative u.
    dim=n+1+sum(1+len(a) for a in arrays)
    rows=sum(1+len(a) for a in arrays)
    A=lil_matrix((rows,dim),dtype=float)
    c=np.zeros(dim)
    c[n]=1.
    limits=[(lo,hi)]*n+[(None,None)]
    cursor=n+1
    row=0
    for a in arrays:
        k=len(a)
        z=cursor
        u=cursor+1
        A[row,n]=-1.
        A[row,z]=1.
        A[row,u:u+k]=1/((1-alpha)*k)
        row+=1
        A[row:row+k,:n]=-a
        A[row:row+k,z]=-1.
        for j in range(k):
            A[row+j,u+j]=-1.
        limits += [(None,None)]+[(0.,None)]*k
        row+=k
        cursor+=k+1
    eq=np.zeros((1,dim))
    eq[0,:n]=1.
    A=A.tocsr()
    res=linprog(c,A_ub=A,b_ub=np.zeros(rows),A_eq=eq,b_eq=[1.],bounds=limits,method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError(f"minimax ES solve failed: {res.message}")
    w=pd.Series(res.x[:n],index=assets,name="weight")
    errors={
        "sum_error":abs(float(w.sum())-1.),
        "lower_violation":max(0.,float(lo-w.min())),
        "upper_violation":max(0.,float(w.max()-hi)),
        "inequality_violation":max(0.,float((A@res.x).max())),
    }
    independent=scenario_es(w,scenarios,alpha=alpha)
    worst=max(independent.values())
    errors["objective_error"]=abs(float(res.fun)-worst)
    if max(errors.values())>1e-6:
        raise ArithmeticError("minimax ES failed independent feasibility or objective reconciliation")
    return w,{"solver":"scipy.optimize.linprog highs","status":"optimal",
              "objective_signed_es":float(res.fun),"independent_worst_es":worst,
              "scenario_signed_es":independent,"max_residuals":errors}


def robust_plans(
    returns: pd.DataFrame, *, lookback: int=120, rebalance_every: int=30,
    alpha: float=.95,bounds=(0.,.4),block_len: int=10,seed: int=42,
    stress_fraction: float=.20,bootstrap_replicates: int=2,
) -> tuple[dict[str,AllocationPlan],list[dict]]:
    """Matched historical ES and minimax ES targets fitted on preceding windows."""
    x=finite_returns(returns,min_rows=4)
    lookback=positive_integer(lookback,"lookback",minimum=3)
    cadence=positive_integer(rebalance_every,"rebalance cadence")
    if len(x)<=lookback or (x.to_numpy()<-1).any():
        raise ValueError("matched plans need a complete OOS simple-return path")
    methods=("historical_es","minimax_es")
    targets={m:[] for m in methods}
    audits={m:[] for m in methods}
    comparisons=[]
    for k,i in enumerate(range(lookback,len(x),cadence)):
        train=x.iloc[i-lookback:i]
        sc=training_scenarios(train,block_len=block_len,seed=seed+k,
                              stress_fraction=stress_fraction,bootstrap_replicates=bootstrap_replicates)
        row={}
        for m in methods:
            subset={"historical":sc["historical"]} if m=="historical_es" else sc
            w,solve=minimax_es_weights(subset,alpha=alpha,bounds=bounds)
            targets[m].append(pd.Series(w,name=x.index[i]))
            diag=concentration_diagnostics(w)
            diag.update(train_start=train.index[0],train_end=train.index[-1],
                        train_observations=len(train),forecast_variance=variance_contribution(w,train)["variance"])
            audits[m].append(diag)
            risk=scenario_es(w,sc,alpha=alpha)
            row[m]={"solver":solve,"stress_family_es":risk,"worst_family_es":max(risk.values()),
                    "effective_assets":diag["effective_assets"],"max_weight":diag["max_weight"]}
        improvement=row["historical_es"]["worst_family_es"]-row["minimax_es"]["worst_family_es"]
        if improvement < -1e-6:
            raise ArithmeticError("robust optimum worse than feasible classical candidate")
        comparisons.append({"execution":x.index[i],"train_start":train.index[0],"train_end":train.index[-1],
                            "scenario_rows":{name:len(frame) for name,frame in sc.items()},
                            "worst_es_reduction":improvement,**row})
    plans={}
    for m in methods:
        t=pd.DataFrame(targets[m])
        t.index.name="execution"
        plans[m]=AllocationPlan(t,pd.DataFrame(audits[m],index=t.index),x.index[lookback],m,
                                lookback,cadence,tuple(bounds))
    return plans,comparisons


def support_diagnostics(returns: pd.DataFrame, plan: AllocationPlan) -> dict:
    """Held-out fixed-target losses outside original training scalar-loss support.

    All ambiguity scenarios use training rows, so support cannot grow. Evaluate
    each target against OOS returns until the next scheduled target. These are
    hypothetical target exposures, not realized drifted net execution losses.
    """
    x=finite_returns(returns)
    above=below=n=0
    max_excess=0.
    for label,w in plan.targets.iterrows():
        i=int(x.index.get_loc(label))
        train=x.iloc[i-plan.lookback:i].to_numpy()
        future=x.iloc[i:i+plan.rebalance_every].to_numpy()
        weights=aligned_weights(w,x.columns)
        base=-(train@weights)
        actual=-(future@weights)
        above+=int((actual>base.max()).sum())
        below+=int((actual<base.min()).sum())
        n+=len(actual)
        max_excess=max(max_excess,float((actual-base.max()).max()))
    return {"n":n,"loss_above_training_max":above,"loss_below_training_min":below,
            "maximum_loss_excess":max_excess,"interpretation":"fixed-target experimental exposures; not drifted execution"}


def paired_net_return_intervals(a: pd.Series,b: pd.Series,*,block_lengths=(5,10,20),draws=500,seed=42) -> list[dict]:
    """Descriptive paired circular block intervals of mean net-return difference.

    Both fixed policy paths must share dates; bootstrap is conditional on those
    paths and does not refit weights or provide simultaneous significance.
    """
    if not a.index.equals(b.index):
        raise ValueError("paired allocation paths require identical ordered dates")
    d=(a-b).to_numpy()
    if not np.isfinite(d).all() or len(d)<2:
        raise ValueError("paired allocation differences must be finite")
    n=len(d)
    output=[]
    for length in block_lengths:
        if not 1<=length<n:
            raise ValueError("invalid paired block length")
        rng=np.random.default_rng(seed)
        starts=rng.integers(0,n,size=(draws,math.ceil(n/length)))
        ids=((starts[:,:,None]+np.arange(length))%n).reshape(draws,-1)[:,:n]
        means=d[ids].mean(axis=1)
        output.append({"block_len":length,"draws":draws,"n":n,"mean_robust_minus_classical":float(d.mean()),
                       "percentile_interval":list(map(float,np.quantile(means,[.025,.975])))})
    return output


def run_robust_allocation_study(panel_root: Path) -> dict:
    """Read-only bounded synthetic study, no test-driven policy or cost selection."""
    p=ROBUST_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        plans,train=robust_plans(x,lookback=p["lookback"],rebalance_every=p["rebalance_every"],
                                alpha=p["alpha"],bounds=tuple(p["bounds"]),block_len=p["block_len"],
                                seed=p["scenario_seed"],stress_fraction=p["stress_fraction"],
                                bootstrap_replicates=p["bootstrap_replicates"])
        rows=[]
        for cost in p["costs_bps"]:
            results={m:replay_allocation(x,plan,cost_bps=cost) for m,plan in plans.items()}
            report={}
            for m,result in results.items():
                summary=allocation_oos_summary(result,alpha=p["alpha"])
                if not summary["evaluation_complete"]:
                    raise ArithmeticError("paired allocation paths must complete the same OOS clock")
                summary["evaluation_start"]=summary["evaluation_start"].isoformat()
                summary["evaluation_end"]=summary["evaluation_end"].isoformat()
                summary["gross_turnover_sum"]=float(result["path"].gross_turnover.sum())
                summary["mean_target_effective_assets"]=float(plans[m].audit.effective_assets.mean())
                report[m]=summary
            uncertainty=paired_net_return_intervals(results["minimax_es"]["path"].net_return,
                                                    results["historical_es"]["path"].net_return,
                                                    block_lengths=p["comparison_bootstrap_block_lengths"],
                                                    draws=p["comparison_draws"],seed=p["comparison_seed"])
            rows.append({"cost_bps":cost,"policies":report,"paired_uncertainty":uncertainty})
        for row in train:
            for key in ("execution","train_start","train_end"):
                row[key]=row[key].isoformat()
        panels.append({"provenance":source,"training_rebalances":train,
                       "support":{m:support_diagnostics(x,plan) for m,plan in plans.items()},"cost_scenarios":rows})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"exploratory pinned synthetic returns only; no investment advice, claim of real skill, or OOS tuning",
            "limitations":"finite training-only empirical scenario family; resampling/reweighting does not expand historical support; minimax training improvement is an optimization identity, not held-out evidence; cost model proportional and illustrative; uncertainty intervals conditional on fixed paths and not significance tests"}
    digest=hashlib.sha256(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    return {**report,"receipt_sha256":digest}
