"""Sharp finite-support total-variation probability ambiguity and ES.

Only probability weights on a stipulated finite loss support can change.
No unseen loss extrapolation, population confidence or investment claim.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

from quantai.portfolio._inputs import aligned_weights, confidence, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.cvar import _validate, equal_weight_weights
from quantai.portfolio.nested_tail_risk import weighted_loss_tail
from quantai.validate.inputs import finite_vector

TV_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"deltas":[0.,.025,.05],"bounds":[0.,.4],
    "policies":["equal_weight","tv_minimax_0.000","tv_minimax_0.025","tv_minimax_0.050"],
}
_TOL=1e-7


def _distribution(losses,probabilities,delta):
    x=finite_vector(losses,"finite loss support")
    p=finite_vector(probabilities,"nominal probability")
    if (not len(x) or p.shape!=x.shape or (p<0).any() or not np.isclose(p.sum(),1.,rtol=0,atol=1e-10)
            or not np.isfinite(delta) or not 0<=delta<=1):
        raise ValueError("finite matched support, normalized nonnegative probabilities and TV radius in [0,1] required")
    return x,p/p.sum()


def extremal_probability(losses,probabilities,*,delta:float,upper_loss:bool) -> tuple[np.ndarray,dict]:
    """First-order stochastic extremum in TV ball by endpoint mass transfer.

    Upper loss moves probability from smallest losses to one largest atom;
    lower loss reverses. Equal-valued atoms need no transfer. For every
    threshold below maximum, upper-loss CDF is max(Fp-delta,0); lower-loss CDF
    is min(Fp+delta,1). These imply sharp extrema for monotone risk measures.
    """
    x,p=_distribution(losses,probabilities,delta)
    q=p.copy()
    order=np.argsort(x,kind="stable")
    target=order[-1] if upper_loss else order[0]
    sources=order if upper_loss else order[::-1]
    left=float(delta)
    for i in sources:
        if x[i]==x[target]:
            break
        move=min(left,float(q[i]))
        q[i]-=move
        q[target]+=move
        left-=move
        if left<=0:
            break
    tv=float(np.abs(q-p).sum()/2)
    cdf_error=0.
    for threshold in np.unique(x):
        f=float(p[x<=threshold].sum())
        actual=float(q[x<=threshold].sum())
        desired=(max(0.,f-delta) if threshold<x.max() else 1.) if upper_loss else min(1.,f+delta)
        cdf_error=max(cdf_error,abs(actual-desired))
    if (tv>delta+1e-10 or not np.isclose(q.sum(),1.,rtol=0,atol=1e-10)
            or (q<0).any() or cdf_error>1e-10):
        raise ArithmeticError("constructive probability extremum failed TV/CDF certificate")
    return q,{"tv_used":tv,"cdf_certificate_max_error":cdf_error,
              "probability_sum":float(q.sum()),"mass_transfer":delta-left}


def independent_upper_es_lp(losses,probabilities,*,alpha:float,delta:float) -> dict:
    """Independent max ES LP: q probability, z optimized tail probability.

    sum(q)=sum(z)=1, 0<=z_i<=q_i/(1-alpha), v_i>=|q_i-p_i|,
    sum(v)<=2*delta. Maximize z dot loss. No optimization over loss values.
    """
    confidence(alpha)
    x,p=_distribution(losses,probabilities,delta)
    n=len(x)
    dim=3*n
    # q, z, v
    A=lil_matrix((3*n+1,dim),dtype=float)
    b=np.zeros(3*n+1)
    for i in range(n):
        A[i,n+i]=1.
        A[i,i]=-1./(1-alpha)
        A[n+i,i]=1.
        A[n+i,2*n+i]=-1.
        b[n+i]=p[i]
        A[2*n+i,i]=-1.
        A[2*n+i,2*n+i]=-1.
        b[2*n+i]=-p[i]
    A[-1,2*n:]=1.
    b[-1]=2*delta
    E=np.zeros((2,dim))
    E[0,:n]=1.
    E[1,n:2*n]=1.
    c=np.r_[np.zeros(n),-x,np.zeros(n)]
    A=A.tocsr()
    result=linprog(c,A_ub=A,b_ub=b,A_eq=E,b_eq=[1.,1.],bounds=[(0.,None)]*dim,method="highs")
    if not result.success or result.x is None or not np.isfinite(result.x).all():
        raise ValueError("independent upper ES probability LP failed")
    q,z=result.x[:n],result.x[n:2*n]
    objective=float(z@x)
    errors={"primal_inequality":max(0.,float((A@result.x-b).max())),
            "normalization":float(np.abs(E@result.x-1.).max()),
            "negative_mass":max(0.,float(-result.x.min())),
            "tv_violation":max(0.,float(np.abs(q-p).sum()/2-delta)),
            "tail_cap_violation":max(0.,float((z-q/(1-alpha)).max())),
            "objective_error":abs(objective+float(result.fun))}
    if max(errors.values())>_TOL:
        raise ArithmeticError("independent probability LP certificate failed")
    return {"upper_es":objective,"max_residuals":errors}


def _tail_integral(losses:np.ndarray,prob:np.ndarray,mass:float) -> float:
    order=np.argsort(losses,kind="stable")[::-1]
    remaining=mass
    total=0.
    for i in order:
        take=min(max(remaining,0.),float(prob[i]))
        total+=take*losses[i]
        remaining-=take
    if remaining>1e-10:
        raise ArithmeticError("tail integral probability mass incomplete")
    return float(total)


def worst_es_formula(losses,probabilities,*,alpha:float,delta:float) -> float:
    """Closed supported-loss TV worst ES, independent of extremal construction.

    For tau=1-alpha and delta<tau, (delta*maxloss + original upper-tail
    integral of mass tau-delta)/tau. For delta>=tau, maxloss. The integral
    form avoids dividing by near-zero tail mass before saturation.
    """
    confidence(alpha)
    x,p=_distribution(losses,probabilities,delta)
    tau=1-alpha
    if delta>=tau:
        return float(x.max())
    return float((delta*x.max()+_tail_integral(x,p,tau-delta))/tau)


def tv_tail_bounds(losses,probabilities,*,alpha:float,delta:float,check_lp:bool=True) -> dict:
    """Sharp signed VaR/ES bounds under finite-support TV ambiguity."""
    confidence(alpha)
    x,p=_distribution(losses,probabilities,delta)
    lower,lo_cert=extremal_probability(x,p,delta=delta,upper_loss=False)
    upper,hi_cert=extremal_probability(x,p,delta=delta,upper_loss=True)
    nominal=weighted_loss_tail(x,p,alpha=alpha)
    lo=weighted_loss_tail(x,lower,alpha=alpha)
    hi=weighted_loss_tail(x,upper,alpha=alpha)
    formula=worst_es_formula(x,p,alpha=alpha,delta=delta)
    err=abs(formula-hi["signed_es"])
    if err>_TOL:
        raise ArithmeticError("closed worst ES formula disagrees with stochastic extremum")
    lp=independent_upper_es_lp(x,p,alpha=alpha,delta=delta) if check_lp else None
    if lp and abs(lp["upper_es"]-hi["signed_es"])>_TOL:
        raise ArithmeticError("independent upper ES LP disagrees with constructive bound")
    return {"alpha":alpha,"delta":delta,"nominal_var":nominal["signed_var"],"nominal_es":nominal["signed_es"],
            "signed_var_bounds":[lo["signed_var"],hi["signed_var"]],
            "signed_es_bounds":[lo["signed_es"],hi["signed_es"]],
            "lower_certificate":lo_cert,"upper_certificate":hi_cert,"worst_es_closed_formula":formula,
            "formula_error":err,"independent_upper_lp":lp,"upper_lp_error":abs(lp["upper_es"]-hi["signed_es"]) if lp else None,
            "scope":"sharp conditional ranges on stipulated finite loss support only"}


def tv_minimax_weights(returns:pd.DataFrame,*,alpha:float,delta:float,bounds) -> tuple[pd.Series,dict]:
    """Exact box-constrained worst supported ES LP for uniform prior scenarios."""
    x=finite_returns(returns)
    a=x.to_numpy(dtype=float)
    if (a<-1).any() or not np.isfinite(delta) or not 0<=delta<=1:
        raise ValueError("valid simple return rows and TV radius in [0,1] required")
    nassets=a.shape[1]
    n=len(a)
    lo,hi=_validate(alpha,bounds,nassets)
    if lo<0:
        raise ValueError("long-only TV minimax allocation required")
    tau=1-alpha
    # Numerical saturation only when subtraction leaves floating roundoff.
    saturated=delta>=tau or tau-delta<=1e-15
    if saturated:
        # min max observed portfolio loss.
        A=np.column_stack([-a,-np.ones(n)])
        c=np.r_[np.zeros(nassets),1.]
        limits=[(lo,hi)]*nassets+[(None,None)]
    else:
        # w, max epigraph t, higher-confidence threshold z, positive excess u.
        dim=nassets+2+n
        A=lil_matrix((2*n,dim),dtype=float)
        A[:n,:nassets]=-a
        A[:n,nassets]=-1.
        A[n:,:nassets]=-a
        A[n:,nassets+1]=-1.
        for i in range(n):
            A[n+i,nassets+2+i]=-1.
        A=A.tocsr()
        c=np.r_[np.zeros(nassets),delta/tau,(tau-delta)/tau,np.full(n,1/(tau*n))]
        limits=[(lo,hi)]*nassets+[(None,None),(None,None)]+[(0.,None)]*n
    E=np.zeros((1,len(c)))
    E[0,:nassets]=1.
    result=linprog(c,A_ub=A,b_ub=np.zeros(A.shape[0]),A_eq=E,b_eq=[1.],bounds=limits,method="highs")
    if not result.success or result.x is None or not np.isfinite(result.x).all():
        raise ValueError("TV minimax portfolio LP failed")
    w=pd.Series(result.x[:nassets],index=x.columns,name="weight")
    losses=-(a@w.to_numpy())
    cert=tv_tail_bounds(losses,np.full(n,1/n),alpha=alpha,delta=delta)
    obj=cert["signed_es_bounds"][1]
    errors={"sum_error":abs(float(w.sum())-1.),"box_violation":max(0.,float(lo-w.min()),float(w.max()-hi)),
            "primal_inequality":max(0.,float((A@result.x).max())),
            "objective_error":abs(float(result.fun)-obj)}
    if max(errors.values())>_TOL:
        raise ArithmeticError("TV portfolio LP independent objective or feasibility failed")
    return w,{"solver_status":"optimal","delta":delta,"saturated_at_max_loss":saturated,
              "lp_objective":float(result.fun),"independent_worst_es":obj,"max_residuals":errors}


def run_tv_ambiguity_study(panel_root:Path) -> dict:
    """Fixed three-panel prior-only allocation, hindsight risk separate."""
    p=TV_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        records=[]
        for i in range(p["lookback"],len(x),p["rebalance_every"]):
            train=x.iloc[i-p["lookback"]:i]
            held=x.iloc[i:i+p["rebalance_every"]]
            weights={"equal_weight":(equal_weight_weights(train,tuple(p["bounds"])),None)}
            for delta in p["deltas"]:
                weights[f"tv_minimax_{delta:.3f}"]=tv_minimax_weights(train,alpha=p["alpha"],delta=delta,bounds=tuple(p["bounds"]))
            row={}
            for name,(w,certificate) in weights.items():
                a=-(train.to_numpy()@aligned_weights(w,train.columns))
                b=-(held.to_numpy()@aligned_weights(w,held.columns))
                train_risks=[tv_tail_bounds(a,np.full(len(a),1/len(a)),alpha=p["alpha"],delta=d) for d in p["deltas"]]
                held_risks=[tv_tail_bounds(b,np.full(len(b),1/len(b)),alpha=p["alpha"],delta=d) for d in p["deltas"]]
                row[name]={"weights":w.to_dict(),"optimization_certificate":certificate,"training_tv":train_risks,
                           "heldout_hindsight_tv":held_risks,"observed_heldout_signed_es":held_risks[0]["nominal_es"],
                           "heldout_loss_above_training_max_count":int((b>a.max()).sum())}
            # Compare each δ-optimum to all other feasible targets on its own
            # training objective; no use of heldout values for target selection.
            for j,delta in enumerate(p["deltas"]):
                name=f"tv_minimax_{delta:.3f}"
                optimum=row[name]["training_tv"][j]["signed_es_bounds"][1]
                if any(optimum>r["training_tv"][j]["signed_es_bounds"][1]+_TOL for r in row.values()):
                    raise ArithmeticError("TV target failed feasible comparator objective check")
            records.append({"train_end":train.index[-1].isoformat(),"heldout_start":held.index[0].isoformat(),
                            "heldout_end":held.index[-1].isoformat(),"policies":row})
        paired=[]
        for j,delta in enumerate(p["deltas"]):
            if j==0:
                continue
            name=f"tv_minimax_{delta:.3f}"
            ref="tv_minimax_0.000"
            paired.append({"policy":name,"reference":ref,"n_rebalances":len(records),
                           "mean_training_target_delta_upper_es_difference":float(np.mean([
                               r["policies"][name]["training_tv"][j]["signed_es_bounds"][1]
                               -r["policies"][ref]["training_tv"][j]["signed_es_bounds"][1] for r in records])),
                           "mean_observed_heldout_es_difference":float(np.mean([
                               r["policies"][name]["observed_heldout_signed_es"]
                               -r["policies"][ref]["observed_heldout_signed_es"] for r in records]))})
        panels.append({"source":source,"rebalances":records,"paired_descriptives":paired})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic fixed-support probability ambiguity and prior-only portfolio targets; no prospective or investment/trade claim",
            "limitations":"Total variation shifts mass only among stipulated observed support atoms; no unobserved loss extrapolation. TV radii fixed, not confidence levels or estimated population distances. Training minimax objective optimum does not imply held-out risk reduction. Held-out TV range uses hindsight support and is not forecast. Comparisons descriptive, no winner or radius selected."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
