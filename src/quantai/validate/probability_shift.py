"""Known-truth probability calibration under synthetic distribution shift.

Independent chronological cohorts, fixed miscalibrated forecast, calibration-only
Platt fit. Synthetic oracle p is diagnostic only. No test-label fitting,
market event data, prospective claims or registered outputs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, xlogy
from scipy.stats import t

SCHEMA="synthetic_probability_shift_v1"
REGIMES=("stationary","covariate_shift","concept_shift")
COHORTS={"train":256,"calibrate":256,"test":512}
REPLICATES=32
BASE_SEED=1687
RAW_SCALE=1.8
RAW_INTERCEPT=.7
EPS=1e-12
BIN_EDGES=(0.,.1,.25,.5,.75,1.)
FORECASTS=("training_climatology","raw","platt_calibration_only","oracle")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def _raw_logit(x: np.ndarray,g: np.ndarray) -> np.ndarray:
    return RAW_SCALE*(-2+1.2*x+.6*g)+RAW_INTERCEPT


def generate_cohorts(regime: str,replicate: int) -> dict:
    """Known Bernoulli event probability, fixed independent cohort seeds.

    Test covariate shift changes X distribution only; concept shift changes
    the conditional intercept only. Train and calibration bytes remain matched
    across regimes via common random draws.
    """
    if regime not in REGIMES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown synthetic calibration design cell")
    result={}
    for phase_index,(phase,n) in enumerate(COHORTS.items()):
        rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate,phase_index]))
        x=rng.normal(size=n)
        g=(rng.random(n)<.45).astype(int)
        if phase=="test" and regime=="covariate_shift":
            x=x+1.5
        intercept=-2+(1.2 if phase=="test" and regime=="concept_shift" else 0.)
        p=expit(intercept+1.2*x+.6*g)
        y=(rng.random(n)<p).astype(int)
        result[phase]={"x":x,"group":g,"truth_p":p,"y":y}
    return result


def _cohort(c: dict,*,with_labels: bool) -> tuple[np.ndarray,np.ndarray,np.ndarray | None]:
    x,g=np.asarray(c["x"],dtype=float),np.asarray(c["group"])
    if x.ndim!=1 or g.shape!=x.shape or not len(x) or not np.isfinite(x).all() or not np.isin(g,[0,1]).all():
        raise ValueError("invalid cohort predictor or group")
    y=None
    if with_labels:
        y=np.asarray(c["y"],dtype=float)
        if y.shape!=x.shape or not np.isin(y,[0,1]).all():
            raise ValueError("invalid event labels")
    return x,g,y


def fit_calibration(train: dict,calibration: dict) -> dict:
    """Climatology on train; Platt slope/intercept on calibration labels only."""
    _,_,y_train=_cohort(train,with_labels=True)
    x,g,y=_cohort(calibration,with_labels=True)
    z=_raw_logit(x,g)
    design=np.column_stack([np.ones(len(z)),z])
    # Tiny fixed L2 penalty makes a single-class finite sample well defined.
    penalty=1e-6
    def objective(b):
        linear=design@b
        loss=np.logaddexp(0,linear)-y*linear
        value=float(loss.mean()+penalty*np.dot(b,b)/2)
        grad=design.T@(expit(linear)-y)/len(y)+penalty*b
        return value,grad
    fitted=minimize(objective,np.array([0.,1.]),jac=True,method="L-BFGS-B",options={"maxiter":1000,"ftol":1e-12,"gtol":1e-9})
    if not fitted.success or not np.isfinite(fitted.x).all():
        raise ValueError("calibration optimization did not converge")
    return {"climatology":float(np.clip(y_train.mean(),EPS,1-EPS)),
            "platt_intercept":float(fitted.x[0]),"platt_slope":float(fitted.x[1]),
            "train_events":int(y_train.sum()),"calibration_events":int(y.sum()),"penalty":penalty}


def issue_probabilities(fit: dict,test_predictors: dict) -> dict[str,np.ndarray]:
    """Test issue function never reads labels or true-p arrays."""
    x,g,_=_cohort(test_predictors,with_labels=False)
    z=_raw_logit(x,g)
    return {"training_climatology":np.full(len(x),fit["climatology"]),"raw":expit(z),
            "platt_calibration_only":expit(fit["platt_intercept"]+fit["platt_slope"]*z)}


def _probabilities(q: np.ndarray,p: np.ndarray,y: np.ndarray) -> tuple[np.ndarray,np.ndarray,np.ndarray]:
    q,p,y=(np.asarray(a,dtype=float) for a in (q,p,y))
    if q.ndim!=1 or not len(q) or p.shape!=q.shape or y.shape!=q.shape:
        raise ValueError("probability/label alignment mismatch")
    if not np.isfinite(q).all() or not np.isfinite(p).all() or not np.isin(y,[0,1]).all() or ((q<0)|(q>1)|(p<0)|(p>1)).any():
        raise ValueError("invalid probabilities or labels")
    return q,p,y


def proper_scores(q: np.ndarray,p: np.ndarray,y: np.ndarray) -> dict:
    """Observed proper scores plus exact expected-risk decomposition.

    Expected Brier loss uses exact q,p. Log score clips q only; xlogy
    evaluates exact Bernoulli entropy and KL including zero-probability terms.
    """
    q,p,y=_probabilities(q,p,y)
    cq=np.clip(q,EPS,1-EPS)
    observed_brier=float(np.mean((q-y)**2))
    observed_log=float(np.mean(-y*np.log(cq)-(1-y)*np.log1p(-cq)))
    irreducible=float(np.mean(p*(1-p)))
    brier_regret=float(np.mean((q-p)**2))
    # Direct expansion from Bernoulli outcomes, independent of decomposition.
    expected_brier=float(np.mean(p*(1-q)**2+(1-p)*q*q))
    entropy=float(np.mean(-xlogy(p,p)-xlogy(1-p,1-p)))
    expected_log=float(np.mean(-p*np.log(cq)-(1-p)*np.log1p(-cq)))
    kl=float(np.mean(xlogy(p,p/cq)+xlogy(1-p,(1-p)/(1-cq))))
    return {"observed_brier":observed_brier,"observed_log":observed_log,
            "expected_brier":expected_brier,"brier_irreducible":irreducible,"brier_regret":brier_regret,
            "expected_log":expected_log,"log_entropy":entropy,"log_regret_kl":kl,
            "brier_identity_error":expected_brier-irreducible-brier_regret,
            "log_identity_error":expected_log-entropy-kl,
            "log_clipped_forecasts":int(((q<EPS)|(q>1-EPS)).sum())}


def reliability(q: np.ndarray,p: np.ndarray,y: np.ndarray) -> dict:
    """Fixed bins with visible counts; observed and known-truth calibration gap."""
    q,p,y=_probabilities(q,p,y)
    idx=np.minimum(np.searchsorted(BIN_EDGES,q,side="right")-1,len(BIN_EDGES)-2)
    rows=[]
    observed_gap=expected_gap=0.
    for i,(lower,upper) in enumerate(zip(BIN_EDGES,BIN_EDGES[1:],strict=False)):
        mask=idx==i
        n=int(mask.sum())
        if n:
            prediction=float(q[mask].mean())
            observed=float(y[mask].mean())
            expected=float(p[mask].mean())
            observed_gap+=n*abs(prediction-observed)/len(q)
            expected_gap+=n*abs(prediction-expected)/len(q)
        else:
            prediction=observed=expected=None
        rows.append({"lower":lower,"upper":upper,"count":n,"mean_forecast":prediction,
                     "observed_rate":observed,"known_expected_rate":expected})
    return {"observations":len(q),"event_count":int(y.sum()),"bins":rows,
            "observed_weighted_gap":observed_gap,"known_expected_weighted_gap":expected_gap}


def evaluate_panel(regime: str,replicate: int) -> dict:
    cohorts=generate_cohorts(regime,replicate)
    fit=fit_calibration(cohorts["train"],cohorts["calibrate"])
    test=cohorts["test"]
    forecasts=issue_probabilities(fit,test)
    p=test["truth_p"]
    forecasts["oracle"]=p.copy()
    y=test["y"]
    scores={}
    for name,q in forecasts.items():
        subgroup={}
        for group in (0,1):
            keep=test["group"]==group
            subgroup[str(group)]=reliability(q[keep],p[keep],y[keep])
        scores[name]={"proper":proper_scores(q,p,y),"reliability":reliability(q,p,y),"subgroups":subgroup}
    source_bytes=b"".join(np.asarray(cohorts[phase][key],dtype="<f8").tobytes()
                          for phase in COHORTS for key in ("x","group","truth_p","y"))
    return {"fit":fit,"scores":scores,"test_events":int(y.sum()),"input_sha256":hashlib.sha256(source_bytes).hexdigest()}


def _mean_interval(values) -> dict:
    x=np.asarray(values,dtype=float)
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return {"mean":center,"mc_ci_low":center-half,"mc_ci_high":center+half,"replicates":len(x)}


def _aggregate_bins(reliabilities: list[dict]) -> list[dict]:
    """Descriptive count-weighted bins; MC inference remains at panel level."""
    out=[]
    for j,(lower,upper) in enumerate(zip(BIN_EDGES,BIN_EDGES[1:],strict=False)):
        rows=[r["bins"][j] for r in reliabilities]
        count=sum(r["count"] for r in rows)
        row={"lower":lower,"upper":upper,"count":count}
        for key in ("mean_forecast","observed_rate","known_expected_rate"):
            row[key]=sum(r["count"]*r[key] for r in rows if r["count"])/count if count else None
        row["empty_bin_replicates"]=sum(r["count"]==0 for r in rows)
        out.append(row)
    return out


def run_probability_shift() -> dict:
    cells=[]
    for regime in REGIMES:
        rows=[evaluate_panel(regime,r) for r in range(REPLICATES)]
        summary={}
        for method in FORECASTS:
            proper_fields=("observed_brier","observed_log","expected_brier","expected_log","brier_regret","log_regret_kl")
            summary[method]={"proper":{k:_mean_interval([r["scores"][method]["proper"][k] for r in rows]) for k in proper_fields},
                "reliability":{k:_mean_interval([r["scores"][method]["reliability"][k] for r in rows])
                               for k in ("observed_weighted_gap","known_expected_weighted_gap")},
                "subgroups":{g:{"known_expected_weighted_gap":_mean_interval([r["scores"][method]["subgroups"][g]["known_expected_weighted_gap"] for r in rows]),
                                "observed_weighted_gap":_mean_interval([r["scores"][method]["subgroups"][g]["observed_weighted_gap"] for r in rows]),
                                "bins":_aggregate_bins([r["scores"][method]["subgroups"][g] for r in rows]),
                                "events":sum(r["scores"][method]["subgroups"][g]["event_count"] for r in rows),
                                "observations":sum(r["scores"][method]["subgroups"][g]["observations"] for r in rows)} for g in ("0","1")},
                "bins":_aggregate_bins([r["scores"][method]["reliability"] for r in rows]),
                "bin_counts":[sum(r["scores"][method]["reliability"]["bins"][j]["count"] for r in rows) for j in range(len(BIN_EDGES)-1)],
                "empty_bin_replicates":[sum(r["scores"][method]["reliability"]["bins"][j]["count"]==0 for r in rows) for j in range(len(BIN_EDGES)-1)],
                "maximum_brier_identity_error":max(abs(r["scores"][method]["proper"]["brier_identity_error"]) for r in rows),
                "maximum_log_identity_error":max(abs(r["scores"][method]["proper"]["log_identity_error"]) for r in rows)}
        comparisons={field:_mean_interval([r["scores"]["raw"]["proper"][field]-r["scores"]["platt_calibration_only"]["proper"][field] for r in rows])
                     for field in ("observed_brier","observed_log","brier_regret","log_regret_kl")}
        cells.append({"regime":regime,"test_events":sum(r["test_events"] for r in rows),"test_observations":REPLICATES*COHORTS["test"],
                      "input_sequence_sha256":_digest([r["input_sha256"] for r in rows]),"methods":summary,
                      "paired_raw_minus_platt":comparisons})
    source=Path(__file__).resolve()
    body={"schema":SCHEMA,"scope":"synthetic_probability_shift_not_market_or_registered_validation",
          "config":{"regimes":list(REGIMES),"cohorts":COHORTS,"replicates":REPLICATES,"base_seed":BASE_SEED,
                    "raw_scale":RAW_SCALE,"raw_intercept":RAW_INTERCEPT,"bin_edges":list(BIN_EDGES),
                    "epsilon":EPS,"forecasts":list(FORECASTS)},
          "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"cells":cells,
          "note":"MC intervals across independent seed panels within each regime, common random draws across regimes; group metrics are descriptive, not universal calibration guarantees. Oracle is diagnostic only; no test-label fitting."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_probability_receipt(receipt: dict) -> bool:
    try:
        return (receipt["receipt_sha256"]==_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"})
                and [r["regime"] for r in receipt["cells"]]==list(REGIMES)
                and all(set(r["methods"])==set(FORECASTS) for r in receipt["cells"]))
    except (ValueError,TypeError,KeyError):
        return False
