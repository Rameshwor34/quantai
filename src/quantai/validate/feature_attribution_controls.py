"""Synthetic correlated-feature attribution and structural-reliance witness.

Known Gaussian structural equations X=U_x, Z=rho X+sqrt(1-rho^2)U_z,
Y=X+epsilon. Fixed forecasts only. Marginal independent replacements may be
off-manifold; conditional resamples preserve joint feature law. Prediction
importance, output reliance, and structural causal effect are different
estimands. No causal inference from observed importance, real/registered data.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

SCHEMA="synthetic_feature_attribution_controls_v1"
RHOS=(0.,.9)
MODELS={"causal_only":(1.,0.),"proxy_only":(0.,.9),"mixed":(.5,.45)}
FEATURES=("x","z")
RESAMPLING=("marginal","conditional")
N=512
REPLICATES=48
NOISE_STD=.5
BASE_SEED=2007


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def generate_panel(rho: float,replicate: int) -> dict:
    """Matched latent innovations across association shift and model arms."""
    if rho not in RHOS or not 0<=replicate<REPLICATES:
        raise ValueError("unknown fixed attribution design cell")
    rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate]))
    x,u,eps,donor_x,donor_z,cond_x,cond_z=rng.normal(size=(7,N))
    z=rho*x+np.sqrt(1-rho*rho)*u
    y=x+NOISE_STD*eps
    return {"x":x,"z":z,"y":y,"u":u,"eps":eps,"donor_x":donor_x,"donor_z":donor_z,
            "cond_x":cond_x,"cond_z":cond_z}


def base_mse(a: float,b: float,rho: float) -> float:
    if not np.isfinite([a,b,rho]).all() or not -1<rho<1:
        raise ValueError("finite coefficients and nonsingular Gaussian feature law required")
    return float((a-1)**2+b*b+2*rho*(a-1)*b+NOISE_STD**2)


def analytic_importance(a: float,b: float,rho: float,feature: str,method: str) -> float:
    """Expected increase in squared prediction loss under specified replacement.

    Marginal replacement independent of both original features and target;
    conditional replacement independent of the original feature residual given
    the other feature. Negative expected importance is possible.
    """
    base_mse(a,b,rho)
    if feature not in FEATURES or method not in RESAMPLING:
        raise ValueError("unknown attribution perturbation")
    if method=="conditional":
        return float(2*a*(1-rho*rho) if feature=="x" else 0.)
    return float(2*a*(1-rho*b) if feature=="x" else -2*rho*(a-1)*b)


def analytic_reliance(a: float,b: float,rho: float,feature: str,method: str) -> float:
    """Expected squared model-output change, not a performance or causal score."""
    base_mse(a,b,rho)
    if feature not in FEATURES or method not in RESAMPLING:
        raise ValueError("unknown attribution perturbation")
    coefficient=a if feature=="x" else b
    scale=1-rho*rho if method=="conditional" else 1.
    return float(2*coefficient**2*scale)


def resample(panel: dict,rho: float,feature: str,method: str) -> tuple[np.ndarray,np.ndarray]:
    """Independent marginal draws or Gaussian conditional draws preserving law."""
    if feature not in FEATURES or method not in RESAMPLING or not np.isfinite(rho) or not -1<rho<1:
        raise ValueError("invalid synthetic perturbation")
    x,z=np.asarray(panel["x"],dtype=float),np.asarray(panel["z"],dtype=float)
    if x.ndim!=1 or z.shape!=x.shape or not len(x) or not np.isfinite(x).all() or not np.isfinite(z).all():
        raise ValueError("invalid aligned features")
    if feature=="x":
        replacement=panel["donor_x"] if method=="marginal" else rho*z+np.sqrt(1-rho*rho)*panel["cond_x"]
        return np.asarray(replacement,dtype=float),z
    replacement=panel["donor_z"] if method=="marginal" else rho*x+np.sqrt(1-rho*rho)*panel["cond_z"]
    return x,np.asarray(replacement,dtype=float)


def structural_intervention(panel: dict,rho: float,a: float,b: float,feature: str,delta: float) -> dict:
    """Exact synthetic do-intervention witness, using known structural equations.

    Shift X by delta and propagate to its child Z and Y; shift Z only and Y is
    unchanged. This is not inferred from permutation importance.
    """
    base_mse(a,b,rho)
    if feature not in FEATURES or not np.isfinite(delta):
        raise ValueError("invalid intervention")
    x,z,y=[np.asarray(panel[k],dtype=float) for k in ("x","z","y")]
    if feature=="x":
        x2=x+delta
        z2=rho*x2+np.sqrt(1-rho*rho)*panel["u"]
        y2=x2+NOISE_STD*panel["eps"]
    else:
        x2,z2,y2=x,z+delta,y
    return {"outcome_change":float(np.mean(y2-y)),
            "prediction_change":float(np.mean((a*x2+b*z2)-(a*x+b*z))),
            "known_outcome_effect":delta if feature=="x" else 0.,
            "known_model_effect":delta*(a+rho*b) if feature=="x" else delta*b}


def evaluate_panel(rho: float,replicate: int) -> dict:
    panel=generate_panel(rho,replicate)
    x,z,y=[panel[key] for key in ("x","z","y")]
    perturbations={}
    for feature in FEATURES:
        for method in RESAMPLING:
            xp,zp=resample(panel,rho,feature,method)
            perturbations[f"{feature}_{method}"]={"x":xp,"z":zp,"correlation":float(np.corrcoef(xp,zp)[0,1]),
                "known_correlation":rho if method=="conditional" else 0.}
    rows={}
    for name,(a,b) in MODELS.items():
        pred=a*x+b*z
        mse=float(np.mean((pred-y)**2))
        methods={}
        for feature in FEATURES:
            for method in RESAMPLING:
                key=f"{feature}_{method}"
                p=perturbations[key]
                perturbed=a*p["x"]+b*p["z"]
                methods[key]={"mse_increase":float(np.mean((perturbed-y)**2)-mse),
                              "known_mse_increase":analytic_importance(a,b,rho,feature,method),
                              "squared_output_reliance":float(np.mean((perturbed-pred)**2)),
                              "known_squared_output_reliance":analytic_reliance(a,b,rho,feature,method),
                              "perturbed_feature_correlation":p["correlation"],
                              "known_perturbed_correlation":p["known_correlation"]}
        rows[name]={"base_mse":mse,"known_base_mse":base_mse(a,b,rho),"perturbations":methods,
                    "structural_intervention":{f:structural_intervention(panel,rho,a,b,f,1.) for f in FEATURES}}
    raw=b"".join(np.asarray(panel[k],dtype="<f8").tobytes() for k in sorted(panel))
    return {"input_sha256":hashlib.sha256(raw).hexdigest(),"models":rows}


def _mean_interval(values: list) -> dict:
    x=np.asarray(values,dtype=float)
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return {"mean":center,"mc_ci_low":center-half,"mc_ci_high":center+half,"replicates":len(x)}


def run_feature_attribution() -> dict:
    cells=[]
    stored={}
    for rho in RHOS:
        panels=[evaluate_panel(rho,r) for r in range(REPLICATES)]
        stored[rho]=panels
        models={}
        for name in MODELS:
            rows=[p["models"][name] for p in panels]
            base={"base_mse":_mean_interval([r["base_mse"] for r in rows]),
                  "known_base_mse":rows[0]["known_base_mse"],
                  "paired_mse_regret_vs_causal":_mean_interval([p["models"][name]["base_mse"]-p["models"]["causal_only"]["base_mse"] for p in panels])}
            base["perturbations"]={}
            for feature in FEATURES:
                for method in RESAMPLING:
                    key=f"{feature}_{method}"
                    vals=[r["perturbations"][key] for r in rows]
                    base["perturbations"][key]={field:_mean_interval([v[field] for v in vals])
                        for field in ("mse_increase","squared_output_reliance","perturbed_feature_correlation")}
                    base["perturbations"][key].update({k:vals[0][k] for k in
                        ("known_mse_increase","known_squared_output_reliance","known_perturbed_correlation")})
            base["structural_interventions"]={f:{k:_mean_interval([r["structural_intervention"][f][k] for r in rows])
                                                for k in ("outcome_change","prediction_change","known_outcome_effect","known_model_effect")}
                                               for f in FEATURES}
            models[name]=base
        cells.append({"rho":rho,"input_sequence_sha256":_digest([p["input_sha256"] for p in panels]),"models":models})
    shift={}
    for name in MODELS:
        shift[name]={"paired_mse_increase_rho09_to_0":_mean_interval([
            a["models"][name]["base_mse"]-b["models"][name]["base_mse"] for a,b in zip(stored[0.],stored[.9],strict=True)]),
            "known_mse_increase":base_mse(*MODELS[name],0.)-base_mse(*MODELS[name],.9)}
    source=Path(__file__).resolve()
    body={"schema":SCHEMA,"scope":"synthetic_attribution_not_observational_causal_or_market_evidence",
          "config":{"rhos":list(RHOS),"models":{k:list(v) for k,v in MODELS.items()},"features":list(FEATURES),
                    "resampling":list(RESAMPLING),"observations":N,"replicates":REPLICATES,
                    "noise_std":NOISE_STD,"base_seed":BASE_SEED},
          "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"cells":cells,"association_shift":shift,
          "note":"Independent simulation panels are MC units, common random latent/perturbation draws across associations/model arms. Conditional perturbation estimates unique-information effect given the other feature, not model usage or causal effect. Structural interventions are from explicit synthetic equations only."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_attribution_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["rho"] for r in receipt["cells"]]==list(RHOS)
                and all(set(r["models"])==set(MODELS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
