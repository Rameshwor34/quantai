"""Prior-only arithmetic mean shrinkage and ellipsoidal mean sensitivity.

No probability/coverage claim is made for the stipulated mean uncertainty
set. These are offline hypothetical allocations; no live order, position
advice, or registered investment-performance inference.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from numbers import Real

import cvxpy as cp
import numpy as np
import pandas as pd

from quantai.portfolio._inputs import (
    admitted_prior_returns,
    aligned_weights,
    finite_returns,
    positive_integer,
    utc_timestamp,
)
from quantai.portfolio.allocation import AllocationPlan, allocation_oos_summary, replay_allocation
from quantai.portfolio.covariance_stability import scaled_certified_minimum_variance, scaled_covariance
from quantai.portfolio.cvar import _validate, shrunk_covariance


@dataclass(frozen=True)
class MeanPrior:
    """Caller-stipulated common-base per-period arithmetic mean vector."""

    means: pd.Series
    observed_at: pd.Timestamp
    receipt_sha256: str
    description: str


@dataclass(frozen=True)
class MeanPolicy:
    shrinkage: float
    uncertainty_radius: float
    risk_aversion: float
    effective_sample_size: int
    bounds: tuple[float, float]
    base_currency: str


def _number(v, name, lower=0., upper=None):
    if (isinstance(v,(bool,np.bool_)) or not isinstance(v,Real) or not np.isfinite(v)
            or v < lower or (upper is not None and v > upper)):
        raise ValueError(f"invalid {name}")
    return float(v)


def _prior_vector(prior, assets, decision):
    observed = utc_timestamp(prior.observed_at, "prior observed")
    if observed >= decision:
        raise ValueError("declared mean prior must be observed before decision")
    if (not isinstance(prior.receipt_sha256,str) or not re.fullmatch("[0-9a-f]{64}",prior.receipt_sha256)
            or not isinstance(prior.description,str) or not prior.description.strip()):
        raise ValueError("explicit prior description and receipt hash required")
    p=prior.means
    if (not isinstance(p,pd.Series) or not p.index.is_unique or len(p)!=len(assets)
            or not assets.isin(p.index).all()
            or any(isinstance(v,(bool,np.bool_,complex,np.complexfloating)) for v in p)):
        raise ValueError("prior requires complete real asset-labelled mean values")
    a=p.reindex(assets).to_numpy(dtype=float)
    if not np.isfinite(a).all() or (a < -1).any():
        raise ValueError("prior simple arithmetic means must be finite and >= -100%")
    return a


def expected_return_target(
    training: pd.DataFrame, prior: MeanPrior, policy: MeanPolicy, *, decision_at,
    expected_return_labels: pd.DatetimeIndex, return_observed_at: pd.Series,
    method: str = "optimized",
) -> dict:
    """Maximize shrunk mean minus variance and model mean uncertainty penalties.

    All means/variances are per observation (not annualized). With shrunk
    mean mu and Ledoit-Wolf C, the worst mean over
    {mu + C^(1/2)u/sqrt(n_eff): ||u||<=radius} yields
    mu'w - radius*sqrt(w'Cw/n_eff). The effective sample count and radius
    are declared sensitivity assumptions, not estimated confidence coverage.
    A fixed prior is not treated as certain when shrinkage equals one.
    """
    decision=utc_timestamp(decision_at,"decision")
    x, observed=admitted_prior_returns(training,decision_at=decision,
        expected_return_labels=expected_return_labels,return_observed_at=return_observed_at)
    if method not in {"optimized","equal_weight","minimum_variance"}:
        raise ValueError("unknown fixed expected-return method")
    b=_prior_vector(prior,x.columns,decision)
    lam=_number(policy.shrinkage,"shrinkage",upper=1.)
    radius=_number(policy.uncertainty_radius,"uncertainty radius")
    gamma=_number(policy.risk_aversion,"risk aversion")
    n_eff=positive_integer(policy.effective_sample_size,"effective sample size")
    if n_eff > len(x):
        raise ValueError("effective sample size cannot exceed prior observations")
    lo,hi=_validate(.95,policy.bounds,len(x.columns))
    if lo<0:
        raise ValueError("long-only allocation requires nonnegative bounds")
    if not isinstance(policy.base_currency,str) or not re.fullmatch("[A-Z]{3}",policy.base_currency):
        raise ValueError("declare common base currency")
    sample=x.mean().to_numpy(dtype=float)
    mu=(1-lam)*sample+lam*b
    covariance=shrunk_covariance(x)
    c,eigen,scale=scaled_covariance(covariance)
    eig,vec=np.linalg.eigh(c)
    root=np.sqrt(np.maximum(eig,0.))[:,None]*vec.T
    mean_uncertainty_scale=np.sqrt(scale/n_eff)
    risk_coefficient=gamma*scale/2
    uncertainty_coefficient=radius*mean_uncertainty_scale
    # Every simple-return mean must be >= -1. Reject an ellipsoid whose
    # marginal worst case would include economically impossible means,
    # rather than calling its unconstrained support a financial bound.
    coordinate_floor=mu-uncertainty_coefficient*np.sqrt(np.maximum(np.diag(c),0.))
    if not np.isfinite(coordinate_floor).all() or (coordinate_floor < -1.).any():
        raise ValueError("stipulated uncertainty set includes impossible simple-return means below -100%")
    size=max(float(np.abs(mu).max()),risk_coefficient*float(eigen[-1]),
             uncertainty_coefficient*np.sqrt(float(eigen[-1])),1e-12)
    if not np.isfinite([size,risk_coefficient,uncertainty_coefficient]).all() or not np.isfinite(mu).all():
        raise ValueError("expected-return model coefficients exceed numerical range")

    def score(w):
        scaled_var=max(float(w@c@w),0.)
        variance=scaled_var*scale
        norm=np.sqrt(scaled_var)
        point=float(mu@w)
        penalty=uncertainty_coefficient*norm
        risk_penalty=risk_coefficient*scaled_var
        adverse=mu.copy()
        if norm>0 and radius:
            adverse=mu-uncertainty_coefficient*(c@w)/norm
        utility=point-penalty-risk_penalty
        if not np.isfinite(np.r_[variance,point,penalty,risk_penalty,utility,adverse]).all():
            raise ValueError("model objective exceeds numerical range")
        witness_error=abs(float(adverse@w)-(point-penalty))
        if witness_error>1e-9*size:
            raise ArithmeticError("worst-mean ellipsoid witness fails objective reconciliation")
        return {"prior_shrunk_mean":point,"per_observation_variance":variance,
                "mean_uncertainty_penalty":float(penalty),"risk_penalty":float(risk_penalty),
                "worst_stipulated_mean":point-penalty,"worst_mean_vector":pd.Series(adverse,index=x.columns),
                "utility":utility,"worst_mean_witness_error":witness_error}

    equal=np.full(len(b),1/len(b))
    receipt=None
    if method=="equal_weight":
        candidate=equal
    elif method=="minimum_variance":
        w,receipt=scaled_certified_minimum_variance(covariance,bounds=(lo,hi))
        candidate=aligned_weights(w,x.columns)
    elif (not np.any(mu-mu[0]) and (not scale or (not gamma and not radius))):
        candidate=equal
        receipt={"solver_status":"constant_objective_equal_weight_witness"}
    else:
        w=cp.Variable(len(b))
        objective=mu@w/size-(risk_coefficient/size)*cp.quad_form(w,cp.psd_wrap(c))
        if uncertainty_coefficient:
            objective-=uncertainty_coefficient/size*cp.norm(root@w,2)
        problem=cp.Problem(cp.Maximize(objective),[cp.sum(w)==1,w>=lo,w<=hi])
        for solver_tolerance in (1e-9, 1e-8):
            try:
                problem.solve(solver=cp.CLARABEL,tol_gap_abs=solver_tolerance,
                              tol_feas=solver_tolerance,tol_gap_rel=solver_tolerance)
            except cp.error.SolverError:
                continue
            if problem.status==cp.OPTIMAL and w.value is not None and np.isfinite(problem.value):
                break
        else:
            raise ValueError(f"expected-return optimizer not optimal: {problem.status}")
        raw=np.asarray(w.value,dtype=float)
        if not np.isfinite(raw).all() or abs(float(raw.sum())-1)>1e-8 or raw.min()<lo-1e-8 or raw.max()>hi+1e-8:
            raise ValueError("expected-return optimizer returned infeasible weights")
        candidate=np.maximum(raw,0.)
        candidate/=candidate.sum()
        actual=score(candidate)["utility"]/size
        error=abs(actual-float(problem.value))
        if error>1e-7 or actual<score(equal)["utility"]/size-1e-8:
            raise ValueError("expected-return solution failed independent objective/equal-weight check")
        receipt={"solver_status":"optimal_numerically_checked","scaled_objective_error":error,"solver_tolerance":solver_tolerance}
    violation=max(abs(float(candidate.sum())-1),float(lo-candidate.min()),float(candidate.max()-hi),0.)
    if violation>1e-8 or (candidate<0).any():
        raise ValueError("expected-return weights violate declared box")
    return {"weights":pd.Series(candidate,index=x.columns,name="weight"),"method":method,
            "decision_at":decision,"train_start":x.index[0],"train_end":x.index[-1],"train_observations":len(x),
            "latest_return_observed_at":observed.max(),"base_currency":policy.base_currency,
            "sample_mean":pd.Series(sample,index=x.columns),"prior_mean":pd.Series(b,index=x.columns),
            "shrunk_mean":pd.Series(mu,index=x.columns),"prior_observed_at":prior.observed_at,
            "prior_receipt_sha256":prior.receipt_sha256,"prior_description":prior.description,
            "shrinkage":lam,"uncertainty_radius":radius,"effective_sample_size":n_eff,"risk_aversion":gamma,
            "box_violation":violation,"solver_receipt":receipt,"score":score(candidate)}


def expected_return_plan(
    returns: pd.DataFrame, prior: MeanPrior, policy: MeanPolicy, *, return_observed_at: pd.Series,
    expected_return_labels: pd.DatetimeIndex, lookback: int, rebalance_every: int,
    evaluation_start, method: str = "optimized",
) -> AllocationPlan:
    """Freeze one named policy; never select it using realized observations."""
    x=finite_returns(returns,min_rows=4)
    if not isinstance(x.index,pd.DatetimeIndex) or str(x.index.tz)!="UTC":
        raise ValueError("returns require ordered UTC observation starts")
    if not isinstance(expected_return_labels,pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("return labels must match the declared complete observation calendar")
    if not isinstance(return_observed_at,pd.Series) or not return_observed_at.index.equals(x.index):
        raise ValueError("all return observation clocks must align exactly")
    if (x.to_numpy() < -1).any():
        raise ValueError("simple returns cannot be below -100%")
    lookback=positive_integer(lookback,"lookback",minimum=3)
    cadence=positive_integer(rebalance_every,"rebalance_every")
    start=utc_timestamp(evaluation_start,"evaluation_start")
    if start not in x.index or x.index.get_loc(start)<lookback:
        raise ValueError("evaluation start requires full prior lookback")
    targets,audits=[],[]
    for i in range(x.index.get_loc(start),len(x),cadence):
        sl=slice(i-lookback,i)
        r=expected_return_target(x.iloc[sl],prior,policy,decision_at=x.index[i],
            expected_return_labels=expected_return_labels[sl],return_observed_at=return_observed_at.iloc[sl],method=method)
        targets.append(r["weights"].rename(x.index[i]))
        audits.append({k:r[k] for k in ("train_start","train_end","train_observations","latest_return_observed_at",
            "prior_observed_at","prior_receipt_sha256","shrinkage","uncertainty_radius","effective_sample_size","risk_aversion")}
            | {"forecast_period_mean":r["score"]["prior_shrunk_mean"],
               "worst_stipulated_period_mean":r["score"]["worst_stipulated_mean"],
               "forecast_variance":r["score"]["per_observation_variance"],"solver_receipt":r["solver_receipt"]})
    t=pd.DataFrame(targets)
    t.index.name="execution"
    return AllocationPlan(t,pd.DataFrame(audits,index=t.index),start,
                          f"expected_return:{method}",lookback,cadence,policy.bounds)


def evaluate_expected_return_plan(returns: pd.DataFrame, plan: AllocationPlan, *, cost_bps: float) -> dict:
    """Matched OOS blocks: forecast error on fixed targets, separate costed NAV replay."""
    result=replay_allocation(returns,plan,cost_bps=cost_bps)
    gross=replay_allocation(returns,plan,cost_bps=0.)
    blocks=[]
    for i, label in enumerate(plan.targets.index):
        end=plan.targets.index[i+1] if i+1<len(plan.targets) else None
        x=returns.loc[label:] if end is None else returns.loc[(returns.index>=label)&(returns.index<end)]
        w=aligned_weights(plan.targets.loc[label],x.columns)
        observed=float((x.to_numpy(dtype=float)@w).mean())
        predicted=float(plan.audit.loc[label,"forecast_period_mean"])
        blocks.append({"decision":label,"evaluation_end":x.index[-1],"observations":len(x),
                       "forecast_fixed_target_period_mean":predicted,
                       "observed_fixed_target_period_mean":observed,"forecast_error":predicted-observed})
    errors=np.array([r["forecast_error"] for r in blocks])
    return {"scope":"descriptive fixed-target mean forecast error and separate hypothetical self-financing replay",
            "blocks":blocks,"mean_absolute_block_forecast_error":float(np.abs(errors).mean()),
            "mean_signed_block_forecast_error":float(errors.mean()),
            "costed_replay":allocation_oos_summary(result),"zero_cost_replay":allocation_oos_summary(gross),
            "complete_costed_path":result["evaluation_complete"],"complete_zero_cost_path":gross["evaluation_complete"]}
