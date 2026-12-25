"""Sharp finite-sample ES attribution and active-tail-face sensitivity.

Empirical ES is convex and positively homogeneous. At tied boundary losses,
valid optimizing tail distributions can give different asset contributions;
individual sharp ranges are not a simultaneously attainable vector.
Synthetic research only, not trading or prospective risk advice.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, confidence, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.cvar import equal_weight_weights
from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.robust_allocation import minimax_es_weights
from quantai.validate.inputs import finite_vector

ES_ATTRIBUTION_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alphas":[.95,.93],"bounds":[0.,.4],"policies":["equal_weight","historical_min_es"],
    "transfer_max_step":.01,
}


def active_tail_face(losses,*,alpha:float) -> dict:
    """Raw tail mass m=(1-alpha)n with per-observation cap one.

    Strictly worse than the ceil(m)-th largest loss are fixed at cap; remaining
    mass is allocated across EXACT equal boundary losses. Integer arithmetic
    close to a positive integer is snapped only at floating roundoff scale.
    This boundary is not necessarily the inverse-ECDF VaR at integer tail mass.
    """
    confidence(alpha)
    loss_vector=finite_vector(losses,"portfolio losses")
    if not len(loss_vector):
        raise ValueError("tail face requires observations")
    m=(1-alpha)*len(loss_vector)
    nearest=round(m)
    if nearest>=1 and abs(m-nearest)<=1e-12*max(1.,m):
        m=float(nearest)
    rank=min(len(loss_vector),max(1,math.ceil(m)))
    boundary=float(np.sort(loss_vector)[-rank])
    strict=loss_vector>boundary
    tied=loss_vector==boundary
    remaining=m-int(strict.sum())
    if remaining<-1e-10 or remaining>int(tied.sum())+1e-10:
        raise ArithmeticError("active tail face mass infeasible")
    remaining=max(0.,min(float(tied.sum()),remaining))
    raw=np.zeros(len(loss_vector))
    raw[strict]=1.
    raw[tied]=remaining/int(tied.sum())
    weights=raw/m
    if not np.isclose(weights.sum(),1.,atol=1e-10,rtol=0) or raw.max()>1+1e-10:
        raise ArithmeticError("symmetric tail allocation mass mismatch")
    objective=float(weights@loss_vector)
    reference=historical_loss_tail(-loss_vector,alpha)[1]
    if abs(objective-reference)>1e-10*max(1.,abs(reference)):
        raise ArithmeticError("active-tail objective disagrees with fractional empirical ES")
    return {"mass":m,"boundary_loss":boundary,"strict":strict,"tied":tied,"remaining":remaining,
            "weights":weights,"signed_es":objective,
            "tail_face_nonunique":bool(int(tied.sum())>1 and 0<remaining<int(tied.sum()))}


def _extreme_face_linear(values:np.ndarray,face:dict,*,maximize:bool) -> float:
    """Optimize a scalar linear functional over bounded boundary mass exactly."""
    v=np.asarray(values,dtype=float)
    if v.shape!=face["strict"].shape or not np.isfinite(v).all():
        raise ValueError("tail-face functional must match observations")
    total=float(v[face["strict"]].sum())
    candidates=np.sort(v[face["tied"]])
    if maximize:
        candidates=candidates[::-1]
    remaining=face["remaining"]
    for val in candidates:
        q=max(0.,min(1.,remaining))
        total+=q*val
        remaining-=q
    if abs(remaining)>1e-10:
        raise ArithmeticError("boundary linear allocation did not exhaust mass")
    return total/face["mass"]


def empirical_es_attribution(returns:pd.DataFrame,weights:pd.Series,*,alpha:float,
                             groups:dict[str,list]|None=None) -> dict:
    """Signed Euler/subgradient allocation with sharp per-component ranges.

    Each contribution w_i E_tail[-r_i] is valid for a maximizing tail measure.
    Symmetric tie weights give one additive allocation. The separate extrema
    are attainable individually but not necessarily jointly. Shares are
    suppressed when total ES is nonpositive.
    """
    x=finite_returns(returns)
    w=aligned_weights(weights,x.columns)
    if (w<0).any() or (x.to_numpy()<-1).any():
        raise ValueError("long-only simple-return attribution required")
    loss=-x.to_numpy()
    face=active_tail_face(loss@w,alpha=alpha)
    es=face["signed_es"]
    components=loss*w
    chosen=face["weights"]@components
    error=abs(float(chosen.sum())-es)
    if error>1e-10*max(1.,abs(es)):
        raise ArithmeticError("Euler ES contributions do not sum to portfolio ES")
    def record(v,symmetric):
        lo=_extreme_face_linear(v,face,maximize=False)
        hi=_extreme_face_linear(v,face,maximize=True)
        if not lo-1e-10<=symmetric<=hi+1e-10:
            raise ArithmeticError("symmetric contribution outside sharp range")
        return {"symmetric_contribution":float(symmetric),"sharp_range":[lo,hi],
                "identification_width":max(0.,hi-lo),"share_of_positive_es":float(symmetric/es) if es>0 else None}
    asset={str(c):record(components[:,i],chosen[i]) for i,c in enumerate(x.columns)}
    group_records={}
    if groups is not None:
        for name,labels in groups.items():
            if not labels or len(set(labels))!=len(labels) or not set(labels)<=set(x.columns):
                raise ValueError("group must identify unique present asset labels")
            ix=[x.columns.get_loc(c) for c in labels]
            group_records[name]=record(components[:,ix].sum(axis=1),chosen[ix].sum())
    return {"n":len(x),"alpha":alpha,"signed_portfolio_es":es,
            "tail_mass":face["mass"],"tail_boundary_loss":face["boundary_loss"],
            "strict_rows":int(face["strict"].sum()),"boundary_tie_rows":int(face["tied"].sum()),
            "remaining_boundary_mass":face["remaining"],"tail_face_nonunique":face["tail_face_nonunique"],
            "asset_contributions":asset,"group_contributions":group_records,
            "negative_symmetric_asset_contributions":int((chosen<0).sum()),
            "max_component_identification_width":max(r["identification_width"] for r in asset.values()),
            "additivity_error":error,"scope":"sharp individual ranges under exact empirical active tail face; not simultaneous extremes"}


def directional_es_sensitivity(returns:pd.DataFrame,weights:pd.Series,direction:pd.Series,*,
                               alpha:float,step:float,bounds=(0.,1.)) -> dict:
    """Exact convex right derivative = max active tail-face directional loss.

    Finite step is a fixed feasible sensitivity, not an implemented change.
    The active-face maximum is the right derivative; minimum is the left
    slope (for the same direction). Convexity provides a supporting-line
    lower bound for the positive finite step.
    """
    x=finite_returns(returns)
    w=aligned_weights(weights,x.columns)
    if not isinstance(direction,pd.Series) or not direction.index.is_unique or not direction.index.equals(x.columns):
        raise ValueError("direction must use exact ordered asset labels")
    d=direction.to_numpy(dtype=float)
    lo,hi=bounds
    if (not np.isfinite(d).all() or not np.isclose(d.sum(),0.,atol=1e-10,rtol=0)
            or not np.isfinite(step) or step<=0 or not 0<=lo<=hi<=1
            or (w<lo-1e-8).any() or (w>hi+1e-8).any()):
        raise ValueError("invalid feasible weight-transfer direction or step")
    moved=w+step*d
    if (moved<lo-1e-8).any() or (moved>hi+1e-8).any():
        raise ValueError("finite transfer step violates box bounds")
    loss=-x.to_numpy()
    face=active_tail_face(loss@w,alpha=alpha)
    directional=loss@d
    right=_extreme_face_linear(directional,face,maximize=True)
    left=_extreme_face_linear(directional,face,maximize=False)
    finite_es=historical_loss_tail(x.to_numpy()@moved,alpha)[1]
    delta=finite_es-face["signed_es"]
    floor=step*right
    if delta<floor-1e-10*max(1.,abs(finite_es)):
        raise ArithmeticError("finite ES change violates convex directional supporting line")
    return {"step":step,"right_derivative":right,"left_derivative":left,"derivative_face_width":right-left,
            "baseline_es":face["signed_es"],"finite_step_es":finite_es,"finite_step_change":delta,
            "directional_lower_bound_change":floor,"supporting_line_slack":delta-floor,
            "scope":"training-only feasible diagnostic transfer, not an optimized or executed change"}


def _diagnostic_transfer(weights:pd.Series,bounds,*,max_step:float) -> tuple[pd.Series,float,str,str]|None:
    """Deterministic largest-weight donor to smallest feasible recipient."""
    w=weights.to_numpy()
    lo,hi=bounds
    donors=np.argsort(-w,kind="stable")
    recipients=np.argsort(w,kind="stable")
    for i in donors:
        for j in recipients:
            if i==j:
                continue
            step=min(max_step,float(w[i]-lo),float(hi-w[j]))
            if step>1e-10:
                d=np.zeros(len(w))
                d[i]=-1.
                d[j]=1.
                return pd.Series(d,index=weights.index),step,str(weights.index[i]),str(weights.index[j])
    return None


def run_es_attribution_study(panel_root:Path) -> dict:
    """Fixed preceding windows and heldout target-level attributions."""
    p=ES_ATTRIBUTION_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        records=[]
        for i in range(p["lookback"],len(x),p["rebalance_every"]):
            train=x.iloc[i-p["lookback"]:i]
            held=x.iloc[i:i+p["rebalance_every"]]
            groups={"first_asset":[x.columns[0]],"remaining_assets":list(x.columns[1:])}
            for alpha in p["alphas"]:
                equal=equal_weight_weights(train,tuple(p["bounds"]))
                classical,_=minimax_es_weights({"historical":train},alpha=alpha,bounds=tuple(p["bounds"]))
                for name,w in (("equal_weight",equal),("historical_min_es",classical)):
                    a=empirical_es_attribution(train,w,alpha=alpha,groups=groups)
                    b=empirical_es_attribution(held,w,alpha=alpha,groups=groups)
                    transfer=_diagnostic_transfer(w,tuple(p["bounds"]),max_step=p["transfer_max_step"])
                    sensitivity=None
                    if transfer is not None:
                        d,step,donor,recipient=transfer
                        sensitivity=directional_es_sensitivity(train,w,d,alpha=alpha,step=step,bounds=tuple(p["bounds"]))
                        sensitivity.update(donor=donor,recipient=recipient)
                    av=a["asset_contributions"]
                    bv=b["asset_contributions"]
                    changes=[bv[k]["symmetric_contribution"]-av[k]["symmetric_contribution"] for k in av]
                    flips=sum(np.sign(av[k]["symmetric_contribution"])!=np.sign(bv[k]["symmetric_contribution"]) for k in av)
                    records.append({"train_start":train.index[0].isoformat(),"train_end":train.index[-1].isoformat(),
                                    "heldout_start":held.index[0].isoformat(),"heldout_end":held.index[-1].isoformat(),
                                    "alpha":alpha,"policy":name,"weights":w.to_dict(),"training":a,"heldout_hindsight":b,
                                    "attribution_shift":{"heldout_minus_training_es":b["signed_portfolio_es"]-a["signed_portfolio_es"],
                                                         "mean_absolute_component_shift":float(np.mean(np.abs(changes))),
                                                         "component_sign_changes":int(flips),
                                                         "largest_contributor_changed":max(av,key=lambda k:av[k]["symmetric_contribution"])!=max(bv,key=lambda k:bv[k]["symmetric_contribution"])},
                                    "training_transfer_diagnostic":sensitivity})
        panels.append({"source":source,"records":records})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic observations and training-only fixed allocations; no investment recommendation, real market risk, or executed directional trade",
            "limitations":"Empirical fractional tail-face attribution with exact boundary ties. Component/group ranges individually sharp, not jointly attainable. Signed contributions need not be nonnegative; shares only for positive ES. Right derivative is local convex directional sensitivity, finite-step lower line not a prediction. Held-out attribution is hindsight on fixed targets, not realized frictional holdings or significance claim; no policy selection."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
