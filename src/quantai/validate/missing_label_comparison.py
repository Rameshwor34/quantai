"""Controlled comparative forecast evaluation with informative missing labels.

Binary known-law outcomes. Missing labels are never imputed; available-case
loss compares a different estimand, IPCW requires defensible selection
probabilities, and partial-identification bounds remain assumption-free for
the realized finite sample. Oracle mechanism/full outcomes are synthetic only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="synthetic_informative_missing_label_v1"
REGIMES=("mcar","mar_group","mnar_outcome")
REPLICATES=48
BASE_SEED=1967
N_CAL=512
N_TEST=1024
TRUE_P=np.array([.2,.8])
FORECAST_A=np.array([.4,.8])
FORECAST_B=np.array([.2,.45])
RETENTION={"mcar":((.6,.6),(.6,.6)),
           "mar_group":((.9,.9),(.2,.2)),
           "mnar_outcome":((.9,.3),(.8,.08))}
CLIP_FLOORS=(.10,.25)
METHODS=("complete_case","estimated_ht","estimated_hajek","oracle_ht","oracle_hajek",
         "estimated_ht_clip_10","estimated_ht_clip_25")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def brier_difference(group: np.ndarray,y: np.ndarray) -> np.ndarray:
    """Squared loss B minus A; positive means A is better."""
    g,y=np.asarray(group),np.asarray(y,dtype=float)
    if g.ndim!=1 or y.shape!=g.shape or not np.isin(g,[0,1]).all() or not np.isin(y,[0,1]).all():
        raise ValueError("aligned binary group and outcome required")
    g=g.astype(int)
    return (FORECAST_B[g]-y)**2-(FORECAST_A[g]-y)**2


def exact_estimands(regime: str) -> dict:
    """Known population full and observed-conditioned Brier differences."""
    if regime not in REGIMES:
        raise ValueError("unknown missingness mechanism")
    retention=np.asarray(RETENTION[regime])
    prob=np.column_stack([1-TRUE_P,TRUE_P])*.5
    differences=np.column_stack([brier_difference(np.arange(2),np.zeros(2)),
                                 brier_difference(np.arange(2),np.ones(2))])
    observed_mass=prob*retention
    group_pi=(observed_mass.sum(axis=1)/.5)
    full=float((prob*differences).sum())
    available=float((observed_mass*differences).sum()/observed_mass.sum())
    # Known marginal group propensity is insufficient for MNAR.
    group_ht=float((observed_mass*differences/group_pi[:,None]).sum())
    return {"full":full,"complete_case":available,"observed_fraction":float(observed_mass.sum()),
            "group_propensities":group_pi.tolist(),"known_group_ht":group_ht,
            "oracle_ht":full,"group_effects":(differences*np.column_stack([1-TRUE_P,TRUE_P])).sum(axis=1).tolist()}


def generate_cohorts(regime: str,replicate: int) -> dict:
    """Shared random draws across mechanisms; independent calibration/test cohorts."""
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen missingness design cell")
    out={}
    retention=np.asarray(RETENTION[regime])
    for j,(phase,n) in enumerate((("calibration",N_CAL),("test",N_TEST))):
        rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,j]))
        group=(rng.random(n)<.5).astype(int)
        labels=(rng.random(n)<TRUE_P[group]).astype(int)
        pi=retention[group,labels]
        observed=rng.random(n)<pi
        out[phase]={"group":group,"latent_y":labels,"observed":observed}
    return out


def mask_labels(cohort: dict) -> dict:
    """Hide unobserved labels before any available-case/IPCW comparison."""
    group=np.asarray(cohort["group"])
    observed=np.asarray(cohort["observed"])
    y=np.asarray(cohort["latent_y"],dtype=float)
    if observed.dtype!=bool or group.shape!=observed.shape or y.shape!=group.shape:
        raise ValueError("misaligned synthetic cohort")
    return {"group":group.copy(),"observed":observed.copy(),"y":np.where(observed,y,np.nan)}


def fit_group_propensity(calibration: dict) -> np.ndarray:
    """Train on group and availability only, Laplace smoothing fixed."""
    g,r=np.asarray(calibration["group"]),np.asarray(calibration["observed"])
    if g.ndim!=1 or r.shape!=g.shape or r.dtype!=bool or not np.isin(g,[0,1]).all():
        raise ValueError("invalid calibration availability data")
    return np.asarray([(int(r[g==j].sum())+1)/(int((g==j).sum())+2) for j in (0,1)])


def _available(masked: dict) -> tuple[np.ndarray,np.ndarray,np.ndarray]:
    g,r,y=np.asarray(masked["group"]),np.asarray(masked["observed"]),np.asarray(masked["y"],dtype=float)
    if (g.ndim!=1 or not len(g) or r.shape!=g.shape or y.shape!=g.shape or r.dtype!=bool or not np.isin(g,[0,1]).all()
            or not np.isin(y[r],[0,1]).all() or not np.isnan(y[~r]).all()):
        raise ValueError("masked data must contain observed binary labels and hidden missing labels")
    return g.astype(int),r,y


def ipcw(d: np.ndarray,pi: np.ndarray,total_rows: int,*,floor: float | None=None) -> dict:
    """Horvitz-Thompson and Hájek with explicit weight clipping and ESS.

    d and pi contain observed rows only. HT divides by all issued rows;
    Hájek normalizes by observed inverse-probability weight sum.
    """
    d,pi=np.asarray(d,dtype=float),np.asarray(pi,dtype=float)
    if (d.ndim!=1 or pi.shape!=d.shape or not np.isfinite(d).all() or (np.abs(d)>1).any()
            or not np.isfinite(pi).all() or ((pi<=0)|(pi>1)).any()
            or isinstance(total_rows,bool) or not isinstance(total_rows,(int,np.integer)) or total_rows<max(1,len(d))):
        raise ValueError("finite observed differential and positive propensity required")
    if floor is not None and not 0<floor<=1:
        raise ValueError("invalid predeclared propensity floor")
    if not len(d):
        return {"ht":0.,"hajek":None,"ess":0.,"max_weight":None,"clipped_rows":0}
    with np.errstate(over="ignore"):
        w=1/np.maximum(pi,floor) if floor is not None else 1/pi
    if not np.isfinite(w).all() or not np.isfinite(w.sum()):
        raise ValueError("unstable inverse probability weights")
    normalized=w/w.max()
    return {"ht":float(np.dot(w/total_rows,d)),"hajek":float(np.dot(normalized,d)/normalized.sum()),
            "ess":float(normalized.sum()**2/np.dot(normalized,normalized)),"max_weight":float(w.max()),
            "clipped_rows":int((pi<floor).sum()) if floor is not None else 0}


def identification_bounds(masked: dict) -> dict:
    """Sharp realized finite-sample bounds without a missingness assumption.

    Missing binary outcomes can each produce either q-dependent difference;
    summing row minima/maxima yields the attainable extrema independently.
    """
    g,r,y=_available(masked)
    observed=float(brier_difference(g[r],y[r]).sum())
    lo=brier_difference(g[~r],np.zeros((~r).sum()))
    hi=brier_difference(g[~r],np.ones((~r).sum()))
    lower=float((observed+np.minimum(lo,hi).sum())/len(g))
    upper=float((observed+np.maximum(lo,hi).sum())/len(g))
    return {"lower":lower,"upper":upper,"width":upper-lower,
            "sign":"positive" if lower>0 else "negative" if upper<0 else "unidentified"}


def evaluate_available(masked: dict,group_propensity: np.ndarray,regime: str) -> dict:
    """Only observed labels enter all practical estimates.

    Oracle true selection mechanism can depend on observed outcomes; it is
    available only because this artificial law is known, not an identification
    claim for unknown MNAR mechanisms.
    """
    if regime not in REGIMES:
        raise ValueError("unknown selection mechanism")
    g,r,y=_available(masked)
    propensity=np.asarray(group_propensity,dtype=float)
    if propensity.shape!=(2,) or not np.isfinite(propensity).all() or ((propensity<=0)|(propensity>1)).any():
        raise ValueError("invalid frozen group propensities")
    d=brier_difference(g[r],y[r])
    estimated=ipcw(d,propensity[g[r]],len(g))
    oracle=ipcw(d,np.asarray(RETENTION[regime])[g[r],y[r].astype(int)],len(g))
    clipped={floor:ipcw(d,propensity[g[r]],len(g),floor=floor) for floor in CLIP_FLOORS}
    return {"observed_count":int(r.sum()),"observed_fraction":float(r.mean()),
            "estimates":{"complete_case":float(d.mean()) if len(d) else None,
                         "estimated_ht":estimated["ht"],"estimated_hajek":estimated["hajek"],
                         "oracle_ht":oracle["ht"],"oracle_hajek":oracle["hajek"],
                         "estimated_ht_clip_10":clipped[.10]["ht"],"estimated_ht_clip_25":clipped[.25]["ht"]},
            "weights":{"estimated":estimated,"oracle":oracle,"clip_10":clipped[.10],"clip_25":clipped[.25]},
            "bounds":identification_bounds(masked)}


def evaluate_panel(regime: str,replicate: int) -> dict:
    cohorts=generate_cohorts(regime,replicate)
    pi=fit_group_propensity(cohorts["calibration"])
    test=cohorts["test"]
    masked=mask_labels(test)
    result=evaluate_available(masked,pi,regime)
    # Explicit synthetic oracle only; excluded from all practical estimates.
    full=float(brier_difference(test["group"],test["latent_y"]).mean())
    raw=b"".join(np.asarray(cohorts[phase][field],dtype="<f8").tobytes()
                 for phase in ("calibration","test") for field in ("group","latent_y","observed"))
    return {**result,"latent_full_sample_difference":full,"estimated_group_propensity":pi.tolist(),
            "input_sha256":hashlib.sha256(raw).hexdigest()}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":center,"mc_ci_low":center-half if half is not None else None,
            "mc_ci_high":center+half if half is not None else None,"defined_panels":len(x)}


def _rate(events: list[bool]) -> dict:
    n=len(events)
    if not n:
        return {"count":0,"panels":0,"rate":None,"mc_ci_low":None,"mc_ci_high":None}
    k=sum(events)
    mc=monte_carlo_tail_interval(k,n)
    return {"count":k,"panels":n,"rate":k/n,"mc_ci_low":mc["ci_low"],"mc_ci_high":mc["ci_high"]}


def run_missing_label_study() -> dict:
    cells=[]
    for regime in REGIMES:
        truth=exact_estimands(regime)
        panels=[evaluate_panel(regime,r) for r in range(REPLICATES)]
        methods={}
        for method in METHODS:
            valid=[r for r in panels if r["estimates"][method] is not None]
            methods[method]={
                "estimate":_mean_interval([r["estimates"][method] for r in valid]),
                "bias_vs_population":_mean_interval([r["estimates"][method]-truth["full"] for r in valid]),
                "paired_error_vs_latent_sample":_mean_interval([r["estimates"][method]-r["latent_full_sample_difference"] for r in valid]),
                "negative_sign_rate":_rate([r["estimates"][method]<0 for r in valid]),
            }
        bounds=[r["bounds"] for r in panels]
        cells.append({"regime":regime,"truth":truth,"input_sequence_sha256":_digest([r["input_sha256"] for r in panels]),
            "observed_fraction":_mean_interval([r["observed_fraction"] for r in panels]),
            "latent_full_sample_difference":_mean_interval([r["latent_full_sample_difference"] for r in panels]),
            "estimated_group_propensity":[_mean_interval([r["estimated_group_propensity"][j] for r in panels]) for j in (0,1)],
            "methods":methods,"weight_diagnostics":{name:{field:_mean_interval([r["weights"][name][field] for r in panels])
                for field in ("ess","max_weight","clipped_rows")} for name in ("estimated","oracle","clip_10","clip_25")},
            "bounds":{"lower":_mean_interval([r["lower"] for r in bounds]),"upper":_mean_interval([r["upper"] for r in bounds]),
                "width":_mean_interval([r["width"] for r in bounds]),
                "contains_latent_full_sample":_rate([b["lower"]-1e-12<=r["latent_full_sample_difference"]<=b["upper"]+1e-12 for b,r in zip(bounds,panels,strict=True)]),
                "identified_positive":_rate([b["sign"]=="positive" for b in bounds]),
                "identified_negative":_rate([b["sign"]=="negative" for b in bounds])}})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_missing_label_comparison_not_market_or_registered_validation",
          "config":{"regimes":list(REGIMES),"replicates":REPLICATES,"base_seed":BASE_SEED,"n_calibration":N_CAL,"n_test":N_TEST,
                    "true_p":TRUE_P.tolist(),"forecast_a":FORECAST_A.tolist(),"forecast_b":FORECAST_B.tolist(),
                    "retention":{k:[list(r) for r in v] for k,v in RETENTION.items()},"clip_floors":list(CLIP_FLOORS)},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                  for name in ("missing_label_comparison.py","robustness.py")}),
          "cells":cells,"note":"Common draws across mechanisms; each seed panel is one MC unit. Available-case estimand differs; group IPCW assumes MAR/positivity, MNAR unknown not identified. Oracle mechanism and latent complete labels are synthetic diagnostics only. Bounds sharp for realized finite sample binary missing labels, not population confidence intervals."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_missing_label_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["methods"])==set(METHODS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
