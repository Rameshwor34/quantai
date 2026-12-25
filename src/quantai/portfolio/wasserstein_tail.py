"""Scalar ceiling-bounded W1 ES and conservative vector portfolio surrogate.

Wasserstein-1 cost is absolute loss-fraction movement (scalar) or sum of
asset-return-fraction movements (vector L1). Exact scalar support expansion
does not imply exact vector minimax on the bounded return support.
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

WASSERSTEIN_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"vector_l1_radii":[0.,.0025,.01],"loss_ceiling":1.,
    "bounds":[0.,.4],"policies":["equal_weight","surrogate_0.0000","surrogate_0.0025","surrogate_0.0100"],
}
_TOL=1e-7


def _inputs(losses,probabilities,alpha,radius,ceiling):
    confidence(alpha)
    x=finite_vector(losses,"scalar losses")
    p=finite_vector(probabilities,"probabilities")
    if (not len(x) or p.shape!=x.shape or (p<0).any() or not np.isclose(p.sum(),1.,rtol=0,atol=1e-10)
            or not np.isfinite([radius,ceiling]).all() or radius<0 or (x>ceiling).any()):
        raise ValueError("valid finite loss atoms below explicit ceiling, probabilities and nonnegative radius required")
    return x,p/p.sum()


def ceiling_transport_witness(losses,probabilities,*,alpha:float,radius:float,ceiling:float) -> tuple[np.ndarray,np.ndarray,dict]:
    """Move fractional original upper-tail mass upward to ceiling.

    For tail mass tau, selected original tail losses stay in tail after
    upward transport. Spend up to tau*(ceiling−nominal ES); uplift ES exactly
    by cost/tau until all tail mass at the ceiling. This constructs an
    attaining scalar distribution under W1 transport budget, allowing new
    ceiling atom only within the stated support.
    """
    x,p=_inputs(losses,probabilities,alpha,radius,ceiling)
    tau=1-alpha
    order=np.argsort(x,kind="stable")[::-1]
    tail=np.zeros(len(x))
    remaining=tau
    for i in order:
        take=min(float(p[i]),max(remaining,0.))
        tail[i]=take
        remaining-=take
    if remaining>1e-10:
        raise ArithmeticError("original scalar tail selection failed")
    moved=np.zeros(len(x))
    budget=radius
    for i in order:
        unit=ceiling-x[i]
        if unit<=0 or tail[i]<=0:
            continue
        take=min(float(tail[i]),max(0.,budget/unit))
        moved[i]=take
        budget-=take*unit
    cost=float(moved@(ceiling-x))
    destination=np.r_[x,ceiling]
    q=np.r_[p-moved,moved.sum()]
    if cost>radius+1e-10 or (q<0).any() or not np.isclose(q.sum(),1.,rtol=0,atol=1e-10):
        raise ArithmeticError("scalar ceiling transport witness infeasible")
    return destination,q,{"transport_cost_used":cost,"moved_probability":float(moved.sum()),
                          "required_saturation_cost":float(tail@(ceiling-x)),
                          "new_ceiling_atom_probability":float(q[-1]),"probability_sum":float(q.sum())}


def independent_ceiling_transport_lp(losses,probabilities,*,alpha:float,radius:float,ceiling:float) -> dict:
    """LP verifies max scalar ES using source mass moved to ceiling + tail mass.

    m_i in [0,p_i], budget Σm_i(U-loss_i)≤ρ, tail density z_i≤
    (p_i-m_i)/tau and z_ceiling≤Σm_i/tau, sum z=1.
    This restricted transport family attains the global Lipschitz/ceiling
    bound, rather than relying on the constructive greedy route.
    """
    x,p=_inputs(losses,probabilities,alpha,radius,ceiling)
    n=len(x)
    tau=1-alpha
    dim=2*n+1
    # m[0:n], original z[n:2n], ceiling z[-1]
    A=lil_matrix((n+2,dim),dtype=float)
    b=np.zeros(n+2)
    for i in range(n):
        A[i,i]=1/tau
        A[i,n+i]=1.
        b[i]=p[i]/tau
    A[n,:n]=-1/tau
    A[n,-1]=1.
    A[n+1,:n]=ceiling-x
    b[n+1]=radius
    E=np.zeros((1,dim))
    E[0,n:]=1.
    c=np.r_[np.zeros(n),-x,-ceiling]
    A=A.tocsr()
    result=linprog(c,A_ub=A,b_ub=b,A_eq=E,b_eq=[1.],
                   bounds=[(0.,float(v)) for v in p]+[(0.,None)]*(n+1),method="highs")
    if not result.success or result.x is None or not np.isfinite(result.x).all():
        raise ValueError("independent scalar ceiling LP failed")
    m=result.x[:n]
    z=result.x[n:]
    objective=float(z@np.r_[x,ceiling])
    errors={"linear_inequality":max(0.,float((A@result.x-b).max())),
            "tail_mass":abs(float(z.sum())-1.),
            "source_mass_cap":max(0.,float((m-p).max())),
            "transport_budget":max(0.,float(m@(ceiling-x)-radius)),
            "tail_cap":max(0.,float((z-np.r_[p-m,m.sum()]/tau).max())),
            "objective_error":abs(objective+float(result.fun))}
    if max(errors.values())>_TOL:
        raise ArithmeticError("independent scalar transport LP certificate failed")
    return {"upper_es":objective,"max_residuals":errors}


def scalar_wasserstein_es(losses,probabilities,*,alpha:float,radius:float,ceiling:float) -> dict:
    """Exact max scalar ES = min(ceiling, nominal ES + radius/(1-alpha)).

    ES Lipschitz inequality gives the upper; ceiling transport and independent
    LP attain it. Ceiling must contain every prior atom. Radius has loss
    fraction units, not TV probability-mass units or a confidence level.
    """
    x,p=_inputs(losses,probabilities,alpha,radius,ceiling)
    nominal=weighted_loss_tail(x,p,alpha=alpha)["signed_es"]
    formula=min(ceiling,nominal+radius/(1-alpha))
    dest,q,cert=ceiling_transport_witness(x,p,alpha=alpha,radius=radius,ceiling=ceiling)
    constructed=weighted_loss_tail(dest,q,alpha=alpha)["signed_es"]
    lp=independent_ceiling_transport_lp(x,p,alpha=alpha,radius=radius,ceiling=ceiling)
    if max(abs(formula-constructed),abs(formula-lp["upper_es"]))>_TOL:
        raise ArithmeticError("scalar W1 formula, construction and LP disagree")
    return {"nominal_es":nominal,"radius_loss_fraction":radius,"loss_ceiling":ceiling,
            "exact_worst_scalar_es":formula,"constructive_es":constructed,"transport_witness":cert,
            "independent_lp":lp,"constructive_error":abs(formula-constructed),
            "independent_lp_error":abs(formula-lp["upper_es"]),
            "saturated_at_ceiling":abs(formula-ceiling)<=1e-12,
            "scope":"exact scalar W1 worst ES under stated ceiling, not vector support minimax"}


def vector_projection_bound(weights:pd.Series,returns:pd.DataFrame,*,alpha:float,radius:float,ceiling:float=1.) -> dict:
    """L1 vector transport -> scalar contraction by ||w||∞.

    For long-only fully invested weights on asset simple-return support
    r_i>=-1, scalar portfolio loss<=1. Exact scalar expanded support gives
    upper bound on projected vector ambiguity; it need not be attained by
    that more restricted vector support. No lower/equality claim in vector space.
    """
    x=finite_returns(returns)
    w=aligned_weights(weights,x.columns)
    if (w<0).any() or (x.to_numpy()<-1).any() or not np.isfinite(radius) or radius<0:
        raise ValueError("long-only simple-return vector bounds and nonnegative radius required")
    if ceiling!=1.:
        raise ValueError("vector simple-return risk contract requires ceiling 1")
    norm=float(np.max(np.abs(w)))
    losses=-(x.to_numpy()@w)
    scalar=scalar_wasserstein_es(losses,np.full(len(x),1/len(x)),alpha=alpha,radius=radius*norm,ceiling=ceiling)
    return {"vector_l1_radius_return_fraction":radius,"portfolio_linf_weight":norm,
            "projected_scalar_radius_upper":radius*norm,
            "uncapped_vector_es_upper_surrogate":scalar["nominal_es"]+radius*norm/(1-alpha),
            "capped_vector_es_upper_bound":scalar["exact_worst_scalar_es"],"scalar_relaxation":scalar}


def surrogate_minimum_weights(returns:pd.DataFrame,*,alpha:float,radius:float,bounds) -> tuple[pd.Series,dict]:
    """Optimize convex *uncapped upper surrogate*, not exact vector minimax.

    Empirical ES epigraph plus radius/(1-alpha) times a max-weight epigraph.
    Box simplex, local HiGHS, independently evaluate objective. Clipping at
    scalar ceiling is deliberately not optimized.
    """
    x=finite_returns(returns)
    a=x.to_numpy()
    n,m=a.shape
    lo,hi=_validate(alpha,bounds,m)
    if lo<0 or (a<-1).any() or not np.isfinite(radius) or radius<0:
        raise ValueError("valid long-only simple returns and nonnegative radius required")
    # w, max-weight t, ES threshold z, positive excess u
    dim=m+2+n
    A=lil_matrix((m+n,dim),dtype=float)
    for i in range(m):
        A[i,i]=1.
        A[i,m]=-1.
    A[m:,:m]=-a
    A[m:,m+1]=-1.
    for i in range(n):
        A[m+i,m+2+i]=-1.
    A=A.tocsr()
    c=np.r_[np.zeros(m),radius/(1-alpha),1.,np.full(n,1/((1-alpha)*n))]
    E=np.zeros((1,dim))
    E[0,:m]=1.
    result=linprog(c,A_ub=A,b_ub=np.zeros(m+n),A_eq=E,b_eq=[1.],
                   bounds=[(lo,hi)]*m+[(0.,1.),(None,None)]+[(0.,None)]*n,method="highs")
    if not result.success or result.x is None or not np.isfinite(result.x).all():
        raise ValueError("uncapped vector upper-surrogate LP failed")
    w=pd.Series(result.x[:m],index=x.columns,name="weight")
    cert=vector_projection_bound(w,x,alpha=alpha,radius=radius)
    independent=cert["uncapped_vector_es_upper_surrogate"]
    errors={"weight_sum":abs(float(w.sum())-1.),"box_violation":max(0.,float(lo-w.min()),float(w.max()-hi)),
            "primal_inequality":max(0.,float((A@result.x).max())),
            "objective_error":abs(float(result.fun)-independent)}
    if max(errors.values())>_TOL:
        raise ArithmeticError("vector surrogate independent objective or feasibility failed")
    return w,{"status":"optimal_uncapped_upper_surrogate_only","lp_objective":float(result.fun),
              "independent_upper_surrogate":independent,"max_residuals":errors}


def run_wasserstein_study(panel_root:Path) -> dict:
    """Fixed prior targets on pinned synthetic panels; heldout hindsight separate."""
    p=WASSERSTEIN_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        rows=[]
        for i in range(p["lookback"],len(x),p["rebalance_every"]):
            train=x.iloc[i-p["lookback"]:i]
            held=x.iloc[i:i+p["rebalance_every"]]
            candidates={"equal_weight":(equal_weight_weights(train,tuple(p["bounds"])),None)}
            for radius in p["vector_l1_radii"]:
                candidates[f"surrogate_{radius:.4f}"]=surrogate_minimum_weights(
                    train,alpha=p["alpha"],radius=radius,bounds=tuple(p["bounds"]))
            records={}
            for name,(w,cert) in candidates.items():
                prior=[vector_projection_bound(w,train,alpha=p["alpha"],radius=r,ceiling=p["loss_ceiling"])
                       for r in p["vector_l1_radii"]]
                hindsight=[vector_projection_bound(w,held,alpha=p["alpha"],radius=r,ceiling=p["loss_ceiling"])
                           for r in p["vector_l1_radii"]]
                records[name]={"weights":w.to_dict(),"optimization_certificate":cert,"training_bounds":prior,
                               "heldout_hindsight_bounds":hindsight,
                               "observed_heldout_es":hindsight[0]["scalar_relaxation"]["nominal_es"]}
            for j,radius in enumerate(p["vector_l1_radii"]):
                name=f"surrogate_{radius:.4f}"
                objective=records[name]["training_bounds"][j]["uncapped_vector_es_upper_surrogate"]
                if any(objective>r["training_bounds"][j]["uncapped_vector_es_upper_surrogate"]+_TOL for r in records.values()):
                    raise ArithmeticError("uncapped surrogate optimum worse than feasible comparator")
            rows.append({"train_end":train.index[-1].isoformat(),"heldout_start":held.index[0].isoformat(),
                         "heldout_end":held.index[-1].isoformat(),"policies":records})
        paired=[]
        for j,radius in enumerate(p["vector_l1_radii"]):
            if j==0:
                continue
            name=f"surrogate_{radius:.4f}"
            ref="surrogate_0.0000"
            paired.append({"policy":name,"reference":ref,"n_rebalances":len(rows),
                           "mean_training_upper_surrogate_difference":float(np.mean([
                               r["policies"][name]["training_bounds"][j]["uncapped_vector_es_upper_surrogate"]
                               -r["policies"][ref]["training_bounds"][j]["uncapped_vector_es_upper_surrogate"] for r in rows])),
                           "mean_observed_heldout_es_difference":float(np.mean([
                               r["policies"][name]["observed_heldout_es"]-r["policies"][ref]["observed_heldout_es"] for r in rows]))})
        panels.append({"source":source,"rebalances":rows,"paired_descriptives":paired})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic returns; exact scalar ceiling-bounded W1 and conservative vector upper surrogate, no trading or market claims",
            "limitations":"Scalar radius in loss-fraction units; vector radius in L1 aggregate asset-return-fraction units. Radii fixed, not confidence distances. Scalar transport allows expanded loss support only up to explicit ceiling 1; vector contraction may be strict and optimizer is NOT exact vector or clipped minimax. Held-out risk hindsight, no selection of radius or policy from outcomes."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
