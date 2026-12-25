"""Synthetic finite-sample conformal intervals under shift and dependence.

Split conformal marginal guarantees require exchangeability. Known-ratio
weighted conformal requires covariate shift with invariant conditional law
and support. Mondrian groups and known-scale oracle are diagnostic. Temporal
and concept shift deliberately violate the guarantees. No market/registered labels.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import norm, t

SCHEMA="synthetic_conformal_shift_v1"
REGIMES=("stationary","covariate_shift","concept_shift","temporal_dependence")
METHODS=("absolute_split","known_scale_normalized","mondrian_group","known_ratio_weighted")
N_CAL=128
N_TEST=512
REPLICATES=32
ALPHA=.1
SHIFT=1.4
CONCEPT_SHIFT=1.5
AR=.7
BASE_SEED=1767


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_cohorts(regime: str,replicate: int) -> dict:
    """Known conditional Gaussian DGP; disjoint independent cohort innovations.

    Temporal stress has stationary AR residuals within each cohort. Known
    conditional coverage means Gaussian marginal over the error process when
    conditioning on x/group only, not prediction-history conditional coverage.
    """
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen conformal design cell")
    out={}
    for i,(phase,n) in enumerate((("calibration",N_CAL),("test",N_TEST))):
        rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,i]))
        x=rng.normal(size=n)
        g=(rng.random(n)<.4).astype(int)
        eps=rng.normal(size=n)
        if regime=="temporal_dependence":
            for k in range(1,n):
                eps[k]=AR*eps[k-1]+np.sqrt(1-AR*AR)*eps[k]
        if phase=="test" and regime=="covariate_shift":
            x=x+SHIFT
        center=.8*x+.2*g
        sigma=.5+g+.3*np.abs(x)
        true_mean=center+(CONCEPT_SHIFT if phase=="test" and regime=="concept_shift" else 0.)
        y=true_mean+sigma*eps
        out[phase]={"x":x,"group":g,"center":center,"sigma":sigma,"true_mean":true_mean,"y":y}
    return out


def split_radius(scores: np.ndarray,alpha: float=ALPHA) -> float:
    """Finite-sample split quantile with augmented +infinity point."""
    scores=np.asarray(scores,dtype=float)
    if scores.ndim!=1 or not np.isfinite(scores).all() or (scores<0).any() or not 0<alpha<1:
        raise ValueError("nonnegative finite calibration scores and valid alpha required")
    rank=math.ceil((len(scores)+1)*(1-alpha))
    return float(np.sort(scores)[rank-1]) if rank<=len(scores) else float("inf")


def weighted_radius(scores: np.ndarray,cal_weights: np.ndarray,test_weights: np.ndarray,alpha: float=ALPHA) -> np.ndarray:
    """Known density-ratio weighted quantile, test mass placed at +infinity.

    For each test weight, target cumulative mass is (1-alpha)*(sum calw+testw).
    If unavailable in the finite calibration scores, the interval is infinite.
    No renormalization dropping the test mass, no clipping of weights.
    """
    s,w,v=(np.asarray(a,dtype=float) for a in (scores,cal_weights,test_weights))
    if (s.ndim!=1 or w.shape!=s.shape or v.ndim!=1 or not np.isfinite(s).all()
            or not np.isfinite(w).all() or not np.isfinite(v).all()
            or (s<0).any() or (w<=0).any() or (v<=0).any() or not 0<alpha<1):
        raise ValueError("finite nonnegative scores and positive finite density weights required")
    if not len(s):
        return np.full(len(v),np.inf)
    order=np.argsort(s,kind="stable")
    sorted_scores=s[order]
    with np.errstate(over="ignore"):
        cumulative=np.cumsum(w[order])
        target=(1-alpha)*(cumulative[-1]+v)
    if not np.isfinite(cumulative).all() or not np.isfinite(target).all():
        raise ValueError("density weight accumulation overflow")
    positions=np.searchsorted(cumulative,target,side="left")
    radii=np.full(len(v),np.inf)
    valid=positions<len(s)
    radii[valid]=sorted_scores[positions[valid]]
    return radii


def density_ratio(x: np.ndarray,shift: float) -> np.ndarray:
    """N(shift,1)/N(0,1) ratio; no clipping."""
    x=np.asarray(x,dtype=float)
    if x.ndim!=1 or not np.isfinite(x).all() or not np.isfinite(shift):
        raise ValueError("invalid known shift predictor")
    ratio=np.exp(shift*x-shift**2/2)
    if not np.isfinite(ratio).all() or (ratio<=0).any():
        raise ValueError("density ratio outside numerically supported range")
    return ratio


def issue_radii(calibration: dict,test_predictors: dict,regime: str) -> dict:
    """Construct all interval radii using calibration labels and test predictors only."""
    if regime not in REGIMES:
        raise ValueError("unknown regime")
    y=np.asarray(calibration["y"],dtype=float)
    ccenter=np.asarray(calibration["center"],dtype=float)
    csigma=np.asarray(calibration["sigma"],dtype=float)
    cg=np.asarray(calibration["group"])
    tx=np.asarray(test_predictors["x"],dtype=float)
    tsigma=np.asarray(test_predictors["sigma"],dtype=float)
    tg=np.asarray(test_predictors["group"])
    if (y.ndim!=1 or ccenter.shape!=y.shape or csigma.shape!=y.shape or cg.shape!=y.shape
            or tx.ndim!=1 or tsigma.shape!=tx.shape or tg.shape!=tx.shape
            or not all(np.isfinite(v).all() for v in (y,ccenter,csigma,tx,tsigma))
            or (csigma<=0).any() or (tsigma<=0).any() or not np.isin(cg,[0,1]).all() or not np.isin(tg,[0,1]).all()):
        raise ValueError("invalid calibration or test predictors")
    scores=np.abs(y-ccenter)
    absolute=np.full(len(tx),split_radius(scores))
    scaled=split_radius(scores/csigma)*tsigma
    group_radii=np.array([split_radius(scores[cg==group]) for group in (0,1)])
    mondrian=group_radii[tg.astype(int)]
    shift=SHIFT if regime=="covariate_shift" else 0.
    weighted=weighted_radius(scores,density_ratio(calibration["x"],shift),density_ratio(tx,shift))
    return {"absolute_split":absolute,"known_scale_normalized":scaled,"mondrian_group":mondrian,
            "known_ratio_weighted":weighted}


def coverage_metrics(center: np.ndarray,radius: np.ndarray,y: np.ndarray,mu: np.ndarray,sigma: np.ndarray) -> dict:
    """Empirical coverage and exact Gaussian predictor-conditional coverage.

    Infinite intervals always cover under the finite Gaussian DGP; report their
    frequency separately. Mean finite width only conditions on finite intervals.
    """
    center,radius,y,mu,sigma=(np.asarray(a,dtype=float) for a in (center,radius,y,mu,sigma))
    if (center.ndim!=1 or not len(center) or any(a.shape!=center.shape for a in (radius,y,mu,sigma))
            or not all(np.isfinite(a).all() for a in (center,y,mu,sigma))
            or np.isnan(radius).any() or (radius<0).any() or (sigma<=0).any()):
        raise ValueError("invalid interval, label or DGP alignment")
    finite=np.isfinite(radius)
    observed=np.abs(y-center)<=radius
    expected=norm.cdf((center+radius-mu)/sigma)-norm.cdf((center-radius-mu)/sigma)
    return {"observations":len(y),"empirical_coverage":float(observed.mean()),
            "expected_predictor_conditional_coverage":float(expected.mean()),
            "infinite_rate":float((~finite).mean()),"finite_count":int(finite.sum()),
            "mean_finite_width":float(2*radius[finite].mean()) if finite.any() else None}


def evaluate_panel(regime: str,replicate: int) -> dict:
    cohorts=generate_cohorts(regime,replicate)
    test=cohorts["test"]
    radii=issue_radii(cohorts["calibration"],test,regime)
    rows={}
    for method,radius in radii.items():
        metrics=coverage_metrics(test["center"],radius,test["y"],test["true_mean"],test["sigma"])
        groups={}
        for group in (0,1):
            keep=test["group"]==group
            groups[str(group)]=coverage_metrics(test["center"][keep],radius[keep],test["y"][keep],
                                               test["true_mean"][keep],test["sigma"][keep])
        rows[method]={"overall":metrics,"groups":groups}
    raw=b"".join(np.asarray(cohorts[phase][key],dtype="<f8").tobytes() for phase in ("calibration","test")
                 for key in ("x","group","center","sigma","true_mean","y"))
    return {"input_sha256":hashlib.sha256(raw).hexdigest(),"methods":rows}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":center,"mc_ci_low":center-half if half is not None else None,
            "mc_ci_high":center+half if half is not None else None,"defined_panels":len(x)}


def _summary(rows: list[dict]) -> dict:
    return {**{field:_mean_interval([r[field] for r in rows]) for field in
               ("empirical_coverage","expected_predictor_conditional_coverage","infinite_rate","mean_finite_width")},
            "observations_descriptive":sum(r["observations"] for r in rows),
            "finite_intervals_descriptive":sum(r["finite_count"] for r in rows)}


def run_conformal_shift() -> dict:
    cells=[]
    for regime in REGIMES:
        panels=[evaluate_panel(regime,r) for r in range(REPLICATES)]
        methods={}
        for method in METHODS:
            records=[p["methods"][method] for p in panels]
            methods[method]={"overall":_summary([r["overall"] for r in records]),
                "groups":{g:_summary([r["groups"][g] for r in records]) for g in ("0","1")},
                "group1_minus_group0_expected_coverage":_mean_interval([
                    r["groups"]["1"]["expected_predictor_conditional_coverage"]-
                    r["groups"]["0"]["expected_predictor_conditional_coverage"] for r in records])}
        cells.append({"regime":regime,"exchangeability_condition":regime=="stationary",
            "known_ratio_covariate_shift_condition":regime in ("stationary","covariate_shift"),
            "input_sequence_sha256":_digest([p["input_sha256"] for p in panels]),"methods":methods})
    source=Path(__file__).resolve()
    body={"schema":SCHEMA,"scope":"synthetic_conformal_shift_not_market_or_registered_validation",
          "config":{"regimes":list(REGIMES),"methods":list(METHODS),"n_calibration":N_CAL,"n_test":N_TEST,
                    "replicates":REPLICATES,"base_seed":BASE_SEED,"alpha":ALPHA,"x_shift":SHIFT,
                    "concept_shift":CONCEPT_SHIFT,"temporal_ar":AR},
          "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"cells":cells,
          "note":"MC mean intervals across independent panels, common random draws across regimes. Marginal exchangeable coverage is not conditional coverage; weighted conformal assumes exact known density ratio and invariant conditional law; temporal stress and concept shift violate these assumptions. Infinite widths explicitly separate; known-scale oracle diagnostic only."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_conformal_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["methods"])==set(METHODS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
