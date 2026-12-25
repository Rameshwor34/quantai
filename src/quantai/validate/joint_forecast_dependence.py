"""Synthetic joint multivariate forecast verification with known covariance.

All candidates share the exact Gaussian marginal forecasts. Joint log,
energy and variogram scores and portfolio tails expose only dependence
misspecification. No real markets, investment advice or registered evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist, pdist
from scipy.stats import norm, t

SCHEMA="synthetic_joint_forecast_dependence_v1"
DIM=4
TRUE_RHOS=(0.,.6)
FORECAST_RHOS=(0.,.6,.9)
ENSEMBLE_SIZES=(16,64)
REPLICATES=32
N_OBS=256
BASE_SEED=1807
TAIL=.05
MARGINAL_ALPHA=.10
PORTFOLIOS={"equal_weight":(.25,.25,.25,.25),"zero_net_contrast":(.5,-.5,0.,0.)}


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def equicorrelation(rho: float) -> np.ndarray:
    if not np.isfinite(rho) or not -1/(DIM-1)<rho<1:
        raise ValueError("equicorrelation covariance must be strictly positive definite")
    return np.full((DIM,DIM),rho)+np.eye(DIM)*(1-rho)


def _cholesky(cov: np.ndarray) -> np.ndarray:
    cov=np.asarray(cov,dtype=float)
    if cov.shape!=(DIM,DIM) or not np.isfinite(cov).all() or not np.allclose(cov,cov.T,atol=1e-12,rtol=0):
        raise ValueError("invalid covariance matrix")
    try:
        return np.linalg.cholesky(cov)
    except np.linalg.LinAlgError as exc:
        raise ValueError("strict positive-definite covariance required") from exc


def _observations(x: np.ndarray) -> np.ndarray:
    x=np.asarray(x,dtype=float)
    if x.ndim!=2 or x.shape[1]!=DIM or not len(x) or not np.isfinite(x).all():
        raise ValueError("finite nonempty joint observation matrix required")
    return x


def gaussian_nll(observations: np.ndarray,cov: np.ndarray) -> np.ndarray:
    x=_observations(observations)
    chol=_cholesky(cov)
    standardized=np.linalg.solve(chol,x.T)
    logdet=2*np.log(np.diag(chol)).sum()
    return .5*(DIM*np.log(2*np.pi)+logdet+(standardized**2).sum(axis=0))


def gaussian_kl(true_cov: np.ndarray,forecast_cov: np.ndarray) -> float:
    """KL(N(0,true)||N(0,forecast)); expected joint log-score regret."""
    a,b=_cholesky(true_cov),_cholesky(forecast_cov)
    transformed=np.linalg.solve(b,a)
    value=.5*((transformed**2).sum()-DIM+2*(np.log(np.diag(b)).sum()-np.log(np.diag(a)).sum()))
    return float(max(0.,value))


def energy_scores(observations: np.ndarray,ensemble: np.ndarray) -> dict:
    """Fair finite iid ensemble energy score and naive plug-in alternative.

    ES=E||X-y||-.5 E||X-X'||. Distinct iid member pairs estimate second
    expectation without diagonal self-distances. The fair estimate may be
    negative in a finite sample; expectation, not every realization, is proper.
    """
    y=_observations(observations)
    members=_observations(ensemble)
    m=len(members)
    if m<2:
        raise ValueError("at least two independent ensemble members required")
    first=cdist(y,members).mean(axis=1)
    pairs=float(pdist(members).sum())
    fair=first-pairs/(m*(m-1))
    naive=first-pairs/(m*m)
    return {"fair":fair,"naive":naive,"diagonal_bias":float(pairs/(m*m*(m-1)))}


def variogram_scores(observations: np.ndarray,cov: np.ndarray) -> np.ndarray:
    """Variogram proper score with p=1, equal pair weights and exact Gaussian moment."""
    y=_observations(observations)
    _cholesky(cov)
    pairs=[]
    for i in range(DIM):
        for j in range(i+1,DIM):
            spread_variance=cov[i,i]+cov[j,j]-2*cov[i,j]
            expected=np.sqrt(2/np.pi)*np.sqrt(spread_variance)
            pairs.append((np.abs(y[:,i]-y[:,j])-expected)**2)
    return np.mean(pairs,axis=0)


def expected_variogram_regret(true_cov: np.ndarray,forecast_cov: np.ndarray) -> float:
    """True excess expected variogram risk = squared discrepancy of exact moments."""
    _cholesky(true_cov)
    _cholesky(forecast_cov)
    differences=[]
    for i in range(DIM):
        for j in range(i+1,DIM):
            a=np.sqrt(2/np.pi)*np.sqrt(true_cov[i,i]+true_cov[j,j]-2*true_cov[i,j])
            b=np.sqrt(2/np.pi)*np.sqrt(forecast_cov[i,i]+forecast_cov[j,j]-2*forecast_cov[i,j])
            differences.append((a-b)**2)
    return float(np.mean(differences))


def portfolio_tail(observations: np.ndarray,true_cov: np.ndarray,forecast_cov: np.ndarray,weights: np.ndarray) -> dict:
    """Synthetic normal loss quantiles under true vs forecast dependence."""
    y=_observations(observations)
    _cholesky(true_cov)
    _cholesky(forecast_cov)
    w=np.asarray(weights,dtype=float)
    if w.shape!=(DIM,) or not np.isfinite(w).all() or not np.any(w!=0):
        raise ValueError("fixed nonzero portfolio required")
    true_sigma=float(np.sqrt(w@true_cov@w))
    sigma=float(np.sqrt(w@forecast_cov@w))
    z=float(norm.ppf(1-TAIL))
    var=sigma*z
    es=sigma*norm.pdf(z)/TAIL
    true_var=true_sigma*z
    true_es=true_sigma*norm.pdf(z)/TAIL
    loss=-y@w
    hits=loss>var
    error=loss-var
    pinball=np.where(error>=0,(1-TAIL)*error,-TAIL*error)
    return {"forecast_var":var,"forecast_es":float(es),"true_var":true_var,"true_es":float(true_es),
            "var_error":var-true_var,"es_error":float(es-true_es),
            "known_breach_probability":float(norm.sf(var/true_sigma)),
            "observed_breach_rate":float(hits.mean()),"observed_breach_count":int(hits.sum()),
            "observed_conditional_breach_loss":float(loss[hits].mean()) if hits.any() else None,
            "mean_quantile_score":float(pinball.mean())}


def evaluate_panel(true_rho: float,replicate: int) -> dict:
    if true_rho not in TRUE_RHOS or not 0<=replicate<REPLICATES:
        raise ValueError("unknown fixed dependence design cell")
    rng_obs=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,0]))
    rng_ens=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,1]))
    true_cov=equicorrelation(true_rho)
    y=rng_obs.normal(size=(N_OBS,DIM))@_cholesky(true_cov).T
    common_ensemble=rng_ens.normal(size=(max(ENSEMBLE_SIZES),DIM))
    true_nll=gaussian_nll(y,true_cov)
    true_variogram=variogram_scores(y,true_cov)
    marginal=np.abs(y)<=norm.ppf(1-MARGINAL_ALPHA/2)
    methods={}
    for rho in FORECAST_RHOS:
        forecast=equicorrelation(rho)
        logscore=gaussian_nll(y,forecast)
        variogram=variogram_scores(y,forecast)
        members=common_ensemble@_cholesky(forecast).T
        energy={}
        for size in ENSEMBLE_SIZES:
            scores=energy_scores(y,members[:size])
            energy[str(size)]={"fair":float(scores["fair"].mean()),"naive":float(scores["naive"].mean()),
                               "diagonal_bias":scores["diagonal_bias"]}
        methods[str(rho)]={"mean_joint_nll":float(logscore.mean()),
            "observed_nll_regret":float((logscore-true_nll).mean()),"known_kl_regret":gaussian_kl(true_cov,forecast),
            "mean_variogram":float(variogram.mean()),"observed_variogram_regret":float((variogram-true_variogram).mean()),
            "known_variogram_regret":expected_variogram_regret(true_cov,forecast),
            "marginal_coverage":marginal.mean(axis=0).tolist(),
            "energy":energy,"portfolio":{name:portfolio_tail(y,true_cov,forecast,np.asarray(w)) for name,w in PORTFOLIOS.items()}}
    return {"input_sha256":hashlib.sha256(np.asarray(y,dtype="<f8").tobytes()+np.asarray(common_ensemble,dtype="<f8").tobytes()).hexdigest(),
            "methods":methods}


def _mean_interval(values: list) -> dict:
    x=np.asarray([v for v in values if v is not None],dtype=float)
    if not len(x):
        return {"mean":None,"mc_ci_low":None,"mc_ci_high":None,"defined_panels":0}
    mean=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))) if len(x)>1 else None
    return {"mean":mean,"mc_ci_low":mean-half if half is not None else None,
            "mc_ci_high":mean+half if half is not None else None,"defined_panels":len(x)}


def run_joint_dependence() -> dict:
    cells=[]
    for true_rho in TRUE_RHOS:
        panels=[evaluate_panel(true_rho,r) for r in range(REPLICATES)]
        forecasts={}
        for rho in FORECAST_RHOS:
            key=str(rho)
            rows=[p["methods"][key] for p in panels]
            truth=[p["methods"][str(true_rho)] for p in panels]
            fields=("mean_joint_nll","observed_nll_regret","known_kl_regret","mean_variogram",
                    "observed_variogram_regret","known_variogram_regret")
            forecasts[key]={**{field:_mean_interval([r[field] for r in rows]) for field in fields},
                "marginal_coverage":[_mean_interval([r["marginal_coverage"][j] for r in rows]) for j in range(DIM)],
                "energy":{str(size):{
                    **{name:_mean_interval([r["energy"][str(size)][name] for r in rows]) for name in ("fair","naive","diagonal_bias")},
                    "paired_fair_regret":_mean_interval([a["energy"][str(size)]["fair"]-b["energy"][str(size)]["fair"]
                                                         for a,b in zip(rows,truth,strict=True)])} for size in ENSEMBLE_SIZES},
                "portfolio":{name:{field:_mean_interval([r["portfolio"][name][field] for r in rows])
                                    for field in ("forecast_var","forecast_es","true_var","true_es","var_error","es_error",
                                                  "known_breach_probability","observed_breach_rate","observed_conditional_breach_loss","mean_quantile_score")}
                              for name in PORTFOLIOS}}
        cells.append({"true_rho":true_rho,"input_sequence_sha256":_digest([p["input_sha256"] for p in panels]),
                      "forecasts":forecasts})
    source=Path(__file__).resolve()
    body={"schema":SCHEMA,"scope":"synthetic_joint_forecast_not_market_or_registered_validation",
          "config":{"dimension":DIM,"true_rhos":list(TRUE_RHOS),"forecast_rhos":list(FORECAST_RHOS),
                    "ensemble_sizes":list(ENSEMBLE_SIZES),"replicates":REPLICATES,"observations":N_OBS,
                    "base_seed":BASE_SEED,"tail":TAIL,"marginal_alpha":MARGINAL_ALPHA,
                    "portfolios":{k:list(v) for k,v in PORTFOLIOS.items()}},
          "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"cells":cells,
          "note":"Each independent panel is the MC unit; true cases and candidate ensembles use common base normals, nested member sizes. Fair energy correction assumes independent iid forecast members independent of observation. Marginal coverage is identical across forecast candidates; VaR/ES are synthetic normal calculations, not recommendations."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_joint_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["true_rho"] for r in receipt["cells"]]==list(TRUE_RHOS)
                and all(set(r["forecasts"])=={str(v) for v in FORECAST_RHOS} for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
