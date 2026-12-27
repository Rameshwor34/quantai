"""Training-only covariance stability and independently bounded minimum variance.

All evaluations use pinned synthetic returns. Variance is per observation in
squared-return units, not portfolio performance or an investment prediction.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from quantai.portfolio._inputs import aligned_weights, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import concentration_diagnostics
from quantai.portfolio.cvar import _validate

COVARIANCE_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "bounds":[0.,.4],"estimators":["sample_ddof1","ledoit_wolf","diagonal","eigenfloor"],
    "eigenfloor_fraction_of_mean_eigenvalue":.01,
    "scaled_certificate_tolerance":1e-7,
}


def _matrix(cov:pd.DataFrame) -> tuple[np.ndarray,np.ndarray,np.ndarray]:
    if (not isinstance(cov,pd.DataFrame) or not len(cov) or not cov.index.is_unique
            or not cov.columns.is_unique or not cov.index.equals(cov.columns)):
        raise ValueError("covariance requires identical ordered unique asset labels")
    c=cov.to_numpy(dtype=float)
    if not np.isfinite(c).all() or not np.allclose(c,c.T,rtol=1e-10,atol=1e-15):
        raise ValueError("covariance must be finite and symmetric")
    c=(c+c.T)/2
    eigen,vec=np.linalg.eigh(c)
    scale=max(float(np.abs(eigen).max()),1e-30)
    if eigen.min() < -1e-10*scale:
        raise ValueError("covariance is materially non-PSD")
    # Numerical roundoff only; no substantive ridge/jitter silently injected.
    if eigen.min()<0:
        eigen=np.maximum(eigen,0)
        c=(vec*eigen)@vec.T
    return c,eigen,vec


def scaled_covariance(covariance: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, float]:
    """Analyze the PSD shape without an absolute covariance jitter or floor."""
    if (not isinstance(covariance, pd.DataFrame) or not len(covariance)
            or not covariance.index.is_unique or not covariance.columns.is_unique
            or not covariance.index.equals(covariance.columns)):
        raise ValueError("covariance requires identical ordered unique asset labels")
    if np.iscomplexobj(covariance.to_numpy()):
        raise ValueError("covariance must be real")
    raw = covariance.to_numpy(dtype=float)
    if not np.isfinite(raw).all():
        raise ValueError("covariance must be finite")
    scale = float(np.abs(raw).max())
    normal = raw / scale if scale else raw
    if not np.allclose(normal, normal.T, rtol=1e-10, atol=1e-12):
        raise ValueError("covariance must be symmetric relative to its scale")
    normalized = pd.DataFrame(normal, index=covariance.index, columns=covariance.columns)
    matrix, eigen, _ = _matrix(normalized)
    return matrix, eigen, scale


def covariance_estimates(training:pd.DataFrame,*,floor_fraction:float=.01) -> dict[str,pd.DataFrame]:
    """Four fixed estimators, all per-observation covariance units.

    Sample and diagonal use n-1; Ledoit-Wolf uses its native ML normalization.
    Eigenfloor clips sample eigenvalues below fixed fraction of mean
    eigenvalue. All-zero covariance remains all zero rather than invent risk.
    """
    x=finite_returns(training,min_rows=2)
    if not np.isfinite(floor_fraction) or not 0<floor_fraction<=1:
        raise ValueError("relative eigenfloor fraction must be in (0,1]")
    sample=x.cov(ddof=1)
    c,eigen,vec=_matrix(sample)
    floor=floor_fraction*float(eigen.mean())
    clipped=(vec*np.maximum(eigen,floor))@vec.T
    lw=LedoitWolf().fit(x.to_numpy()).covariance_
    matrices={"sample_ddof1":c,"ledoit_wolf":lw,"diagonal":np.diag(np.diag(c)),
              "eigenfloor":clipped}
    return {name:pd.DataFrame(a,index=x.columns,columns=x.columns) for name,a in matrices.items()}


def covariance_diagnostics(cov:pd.DataFrame) -> dict:
    """PSD conditioning, rank and spectral effective rank; zero undefined."""
    c,eigen,_=_matrix(cov)
    maximum=float(eigen.max())
    trace=float(eigen.sum())
    tol=1e-10*maximum
    rank=int((eigen>tol).sum()) if maximum>0 else 0
    if trace>0:
        shares=eigen[eigen>0]/trace
        effective=float(np.exp(-np.sum(shares*np.log(shares))))
    else:
        effective=None
    return {"n_assets":len(eigen),"trace":trace,"min_eigenvalue":float(eigen.min()),"max_eigenvalue":maximum,
            "numerical_rank":rank,"effective_rank_entropy":effective,
            "condition_number":maximum/float(eigen.min()) if rank==len(eigen) and maximum>0 else None,
            "singular_at_relative_tolerance":rank<len(eigen),
            "frobenius_norm":float(np.linalg.norm(c,"fro"))}


def _box_linear_min(coeff:np.ndarray,lo:float,hi:float) -> tuple[float,np.ndarray]:
    """Exact minimum linear functional by allocating to smallest coefficients."""
    w=np.full(len(coeff),lo)
    remaining=1-w.sum()
    for i in np.argsort(coeff,kind="stable"):
        add=min(hi-lo,max(0.,remaining))
        w[i]+=add
        remaining-=add
    if abs(remaining)>1e-8 or abs(w.sum()-1)>1e-8:
        raise ArithmeticError("box-linear certificate infeasible")
    return float(coeff@w),w


def certified_minimum_variance(cov:pd.DataFrame,*,bounds=(0.,1.)) -> tuple[pd.Series,dict]:
    """Convex quadratic solve with independent supporting-plane lower bound.

    For PSD C, f(u)>=f(w)+grad f(w)'(u-w). Minimize the linear expression
    over the feasible box simplex exactly by greedy sorted allocation. The
    resulting global lower bound and feasible objective certify numerical gap.
    Scale by mean eigenvalue to avoid tiny covariance misleading tolerances.
    """
    c,eigen,_=_matrix(cov)
    n=len(c)
    lo,hi=_validate(.95,bounds,n)
    if lo<0:
        raise ValueError("long-only minimum variance required")
    initial=np.full(n,1/n)
    scale=float(eigen.mean())
    if scale==0.:
        return pd.Series(initial,index=cov.index,name="weight"),{
            "solver_status":"zero_covariance_any_feasible_weight_optimal","variance":0.,"supporting_plane_lower_bound":0.,
            "absolute_gap":0.,"scaled_gap":0.,"max_weight_residual":0.}
    scaled=c/scale
    def objective(w):
        return float(w@scaled@w)
    def gradient(w):
        return 2*scaled@w
    res=minimize(objective,initial,jac=gradient,bounds=[(lo,hi)]*n,
                 constraints=[{"type":"eq","fun":lambda w:float(w.sum()-1),"jac":lambda w:np.ones(n)}],
                 method="SLSQP",options={"maxiter":1000,"ftol":1e-12})
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError(f"scaled minimum variance solve failed: {res.message}")
    # Reconcile tiny numerical constraint residual by exact box clipping and
    # mass correction, then independently evaluate the certificate there.
    w=np.clip(res.x,lo,hi)
    missing=1-w.sum()
    for i in range(n):
        if missing>0:
            change=min(hi-w[i],missing)
        else:
            change=max(lo-w[i],missing)
        w[i]+=change
        missing-=change
    # SLSQP objective tolerance alone can leave a first-order certificate
    # gap. Deterministic pairwise feasible exact-line-search polishing closes
    # that gap without relaxing the predefined certificate threshold.
    polishing_steps=0
    for _ in range(10000):
        g=gradient(w)
        linear_min,_=_box_linear_min(g,lo,hi)
        f=objective(w)
        lower=f+linear_min-float(g@w)
        gap=f-lower
        if gap<=COVARIANCE_PROTOCOL["scaled_certificate_tolerance"]:
            break
        donors=np.flatnonzero(w>lo+1e-14)
        receivers=np.flatnonzero(w<hi-1e-14)
        if not len(donors) or not len(receivers):
            break
        donor=donors[np.argmax(g[donors])]
        receiver=receivers[np.argmin(g[receivers])]
        improvement=g[donor]-g[receiver]
        if donor==receiver or improvement<=0:
            break
        curvature=scaled[donor,donor]+scaled[receiver,receiver]-2*scaled[donor,receiver]
        maximum=min(w[donor]-lo,hi-w[receiver])
        step=min(maximum,improvement/(2*curvature)) if curvature>0 else maximum
        w[donor]-=step
        w[receiver]+=step
        polishing_steps+=1
    residual=max(abs(float(w.sum())-1),max(0.,float(lo-w.min())),max(0.,float(w.max()-hi)))
    g=gradient(w)
    linear_min,_=_box_linear_min(g,lo,hi)
    f=objective(w)
    lower=f+linear_min-float(g@w)
    gap=f-lower
    if residual>1e-8 or gap<-1e-10 or gap>COVARIANCE_PROTOCOL["scaled_certificate_tolerance"]:
        raise ArithmeticError("minimum variance failed independent convex supporting-plane certificate")
    return pd.Series(w,index=cov.index,name="weight"),{
        "solver_status":"certified_numerical_optimum","variance":f*scale,
        "supporting_plane_lower_bound":lower*scale,"absolute_gap":gap*scale,
        "scaled_gap":gap,"max_weight_residual":residual,"scale_mean_eigenvalue":scale,"polishing_steps":polishing_steps}


def scaled_certified_minimum_variance(covariance: pd.DataFrame, *, bounds=(0., 1.)) -> tuple[pd.Series, dict]:
    """Reuse the supporting-plane certificate after relative covariance normalization.

    The original estimator is not modified; return all absolute quantities
    in the caller's original covariance units. The scaled gap remains
    dimensionless.
    """
    normal, _, scale = scaled_covariance(covariance)
    normalized = pd.DataFrame(normal, index=covariance.index, columns=covariance.columns)
    weights, certificate = certified_minimum_variance(normalized, bounds=bounds)
    for key in ("variance", "supporting_plane_lower_bound", "absolute_gap", "scale_mean_eigenvalue"):
        if key in certificate:
            certificate[key] *= scale
    certificate["covariance_scale"] = scale
    return weights, certificate


def variance_decomposition(weights:pd.Series,cov:pd.DataFrame) -> dict:
    """Signed Euler and nonnegative spectral contributions with reconciliation.

    Individual eigenvectors in a repeated eigenspace are not unique; group
    adjacent near-equal eigenvalues before assigning group interpretation.
    """
    c,eigen,vec=_matrix(cov)
    w=aligned_weights(weights,cov.index)
    if (w<0).any():
        raise ValueError("long-only weights required")
    asset=w*(c@w)
    var=float(w@c@w)
    spectrum=eigen*np.square(vec.T@w)
    scale=max(float(eigen.max()),1e-30)
    groups=[]
    first=0
    for i in range(1,len(eigen)+1):
        if i==len(eigen) or abs(eigen[i]-eigen[first])>1e-10*scale:
            group=float(spectrum[first:i].sum())
            groups.append({"multiplicity":i-first,"eigenvalue_min":float(eigen[first]),
                           "eigenvalue_max":float(eigen[i-1]),"variance_contribution":group,
                           "variance_share":group/var if var>0 else None})
            first=i
    asset_error=abs(float(asset.sum())-var)
    spectral_error=abs(float(spectrum.sum())-var)
    if max(asset_error,spectral_error)>1e-10*scale:
        raise ArithmeticError("Euler/spectral risk decomposition mismatch")
    return {"variance":var,"asset_variance_contributions":dict(zip(cov.index,map(float,asset),strict=True)),
            "asset_variance_shares":dict(zip(cov.index,map(float,asset/var),strict=True)) if var>0 else None,
            "negative_asset_contribution_count":int((asset<0).sum()),
            "spectral_groups":groups,"asset_reconciliation_error":asset_error,"spectral_reconciliation_error":spectral_error,
            "weights_concentration":concentration_diagnostics(weights),
            "basis_note":"near-equal eigenvalues grouped; individual eigenvectors are not identified within repeated eigenspaces"}


def heldout_covariance_diagnostic(weights:pd.Series,estimate:pd.DataFrame,heldout:pd.DataFrame) -> dict:
    """Fixed-target predicted covariance vs hindsight held-out sample variance."""
    x=finite_returns(heldout,min_rows=2)
    if not x.columns.equals(estimate.columns):
        raise ValueError("held-out asset universe differs")
    c,_,_=_matrix(estimate)
    w=aligned_weights(weights,x.columns)
    realized=x.cov(ddof=1).to_numpy()
    forecast_var=float(w@c@w)
    actual_var=float(np.var(x.to_numpy()@w,ddof=1))
    matrix_var=float(w@realized@w)
    if not np.isclose(actual_var,matrix_var,rtol=1e-10,atol=1e-15):
        raise ArithmeticError("held-out scalar variance disagrees with covariance quadratic form")
    norm=float(np.linalg.norm(c,"fro"))
    delta=float(np.linalg.norm(realized-c,"fro"))
    return {"n":len(x),"forecast_variance":forecast_var,"heldout_sample_variance":actual_var,
            "signed_forecast_minus_heldout":forecast_var-actual_var,
            "absolute_variance_error":abs(forecast_var-actual_var),
            "heldout_over_forecast":actual_var/forecast_var if forecast_var>0 else None,
            "covariance_frobenius_shift":delta,"relative_covariance_shift":delta/norm if norm>0 else None,
            "hindsight_only":True}


def run_covariance_study(panel_root:Path) -> dict:
    """Fixed 3 pinned panels ×4 past-only windows ×4 covariance estimators."""
    p=COVARIANCE_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        rows=[]
        for i in range(p["lookback"],len(x),p["rebalance_every"]):
            train=x.iloc[i-p["lookback"]:i]
            heldout=x.iloc[i:i+p["rebalance_every"]]
            estimates=covariance_estimates(train,floor_fraction=p["eigenfloor_fraction_of_mean_eigenvalue"])
            records={}
            for name in p["estimators"]:
                c=estimates[name]
                w,certificate=certified_minimum_variance(c,bounds=tuple(p["bounds"]))
                records[name]={"conditioning":covariance_diagnostics(c),"weights":w.to_dict(),
                               "certificate":certificate,"attribution":variance_decomposition(w,c),
                               "heldout":heldout_covariance_diagnostic(w,c,heldout)}
            rows.append({"train_start":train.index[0].isoformat(),"train_end":train.index[-1].isoformat(),
                         "heldout_start":heldout.index[0].isoformat(),"heldout_end":heldout.index[-1].isoformat(),
                         "estimators":records})
        paired=[]
        for name in p["estimators"][1:]:
            diffs=[]
            for row in rows:
                a=row["estimators"][name]
                b=row["estimators"]["sample_ddof1"]
                diffs.append([a["heldout"]["heldout_sample_variance"]-b["heldout"]["heldout_sample_variance"],
                              a["heldout"]["absolute_variance_error"]-b["heldout"]["absolute_variance_error"],
                              a["attribution"]["weights_concentration"]["effective_assets"]-b["attribution"]["weights_concentration"]["effective_assets"]])
            means=np.mean(diffs,axis=0)
            paired.append({"estimator":name,"reference":"sample_ddof1","n":len(rows),
                           "mean_heldout_variance_difference":float(means[0]),
                           "mean_absolute_variance_error_difference":float(means[1]),
                           "mean_effective_assets_difference":float(means[2])})
        panels.append({"source":source,"rebalances":rows,"paired_descriptives":paired})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic data, preceding-only covariance estimates, fixed-target hindsight variance; no investment advice, trading outcome or winner selection",
            "limitations":"Sample/diagonal ddof=1; Ledoit-Wolf native ML normalization; eigenfloor fixed relative regularization. Condition number undefined for numerical singularity; repeated eigenvectors are not unique. Numerical convex certificate verifies finite estimator optimum, not population variance or future risk; held-out covariance is hindsight, small blocks noisy. Comparisons descriptive dependent across windows, no significance claim."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
