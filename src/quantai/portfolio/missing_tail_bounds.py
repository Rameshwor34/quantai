"""Sharp finite-sample risk identification under stipulated missing-return boxes.

This is a separate partial-identification workflow, not imputation or a change
to fail-closed admission elsewhere. Bounds are conditional on independent
rectangular missing-cell supports; not confidence intervals or market claims.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, confidence
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.forecast import historical_loss_tail
from quantai.validate.inputs import validate_index

MISSING_PROTOCOL={
    "bounded_last_observations":240,"training_observations":120,"alpha":.95,
    "mask_protocols":["intermittent_first_asset","all_asset_block","seeded_scattered"],
    "scattered_fraction":.15,"seed":42,
    "missing_supports":{"wide":[-1.,1.],"narrow":[-.25,.25]},
    "weight_policy":"predeclared equal weights",
}


def _support(support:pd.DataFrame,assets:pd.Index) -> tuple[np.ndarray,np.ndarray]:
    if (not isinstance(support,pd.DataFrame) or not support.index.is_unique
            or not support.index.equals(assets) or not {"lower","upper"}<=set(support.columns)):
        raise ValueError("support must have exact ordered asset labels and lower/upper")
    lo=support.lower.to_numpy(dtype=float)
    hi=support.upper.to_numpy(dtype=float)
    if not np.isfinite([lo,hi]).all() or (lo<-1).any() or (lo>hi).any():
        raise ValueError("finite stipulated simple-return supports require -1 <= lower <= upper")
    return lo,hi


def portfolio_loss_bounds(observed:pd.DataFrame,weights:pd.Series,support:pd.DataFrame) -> pd.DataFrame:
    """Sharp loss interval for each date, allowing NaN solely as explicit missing.

    For nonnegative weights, largest portfolio return uses every missing
    cell's upper return endpoint; smallest uses lower. Observed entries
    remain untouched even if outside stipulated missing-cell supports.
    """
    if not isinstance(observed,pd.DataFrame) or not len(observed) or not len(observed.columns):
        raise ValueError("nonempty labelled partial return frame required")
    validate_index(observed.index,"partial returns")
    if not observed.columns.is_unique or len(set(map(str,observed.columns)))!=len(observed.columns):
        raise ValueError("unique asset labels required")
    x=observed.to_numpy(dtype=float)
    if np.isinf(x).any() or (x[np.isfinite(x)]<-1).any():
        raise ValueError("only NaN missing markers, no infinity or return below -100%")
    w=aligned_weights(weights,observed.columns)
    if (w<0).any():
        raise ValueError("long-only weights required for stated loss bounds")
    lo,hi=_support(support,observed.columns)
    missing=np.isnan(x)
    min_return=np.where(missing,lo,x)@w
    max_return=np.where(missing,hi,x)@w
    if not np.isfinite([min_return,max_return]).all():
        raise ValueError("portfolio loss interval arithmetic nonfinite")
    return pd.DataFrame({"loss_lower":-max_return,"loss_upper":-min_return,
                         "missing_asset_count":missing.sum(axis=1)},index=observed.index)


def _limits(bounds:pd.DataFrame) -> tuple[np.ndarray,np.ndarray]:
    validate_index(bounds.index,"portfolio loss bounds")
    if not len(bounds) or not {"loss_lower","loss_upper"}<=set(bounds.columns):
        raise ValueError("nonempty portfolio loss interval columns required")
    lo=bounds.loss_lower.to_numpy(dtype=float)
    hi=bounds.loss_upper.to_numpy(dtype=float)
    if not np.isfinite([lo,hi]).all() or (lo>hi).any():
        raise ValueError("invalid loss interval endpoints")
    return lo,hi


def empirical_tail_identification(bounds:pd.DataFrame,*,alpha:float) -> dict:
    """Sharp VaR/ES marginal ranges under simultaneous rectangular completion.

    Both inverse-ECDF VaR and integrated fractional ES are coordinatewise
    monotone in losses. All lower or upper endpoints are simultaneous
    feasible worlds under the stated independent boxes, attaining extrema.
    These are finite-sample identification sets, not probabilities.
    """
    lo,hi=_limits(bounds)
    v0,e0=historical_loss_tail(-lo,alpha)
    v1,e1=historical_loss_tail(-hi,alpha)
    return {"n":len(lo),"alpha":alpha,"signed_var_bounds":[v0,v1],"signed_es_bounds":[e0,e1],
            "var_identification_width":v1-v0,"es_identification_width":e1-e0,
            "sharp_under_rectangular_missing_support":True}


def forecast_score_identification(bounds:pd.DataFrame,*,var:float,es:float,alpha:float) -> dict:
    """Sharp scalar identification bounds for fixed prior-trained VaR/ES.

    Exceedances are strict or weak as labelled, tie membership explicit.
    Pinball is convex V-shaped (min at clipped quantile, max endpoints).
    The ES identification moment decreases with loss; upper-loss FZ0 score
    is nondecreasing in loss for ES>0. No missing rows are dropped and no
    score/coverage significance or forecast validity guarantee is asserted.
    """
    confidence(alpha)
    if not np.isfinite([var,es]).all() or es<var:
        raise ValueError("fixed finite forecast ES must be >= VaR")
    lo,hi=_limits(bounds)
    n=len(lo)
    def pin(loss):
        d=loss-var
        return np.maximum(alpha*d,(alpha-1)*d)
    pin_lower=pin(np.clip(var,lo,hi))
    pin_upper=np.maximum(pin(lo),pin(hi))
    def moment(loss):
        return es-var-np.maximum(loss-var,0)/(1-alpha)
    fz=None
    if es>0:
        def score(loss):
            return np.maximum(loss-var,0)/((1-alpha)*es)+var/es+np.log(es)-1
        fz={"status":"computed","mean_bounds":[float(score(lo).mean()),float(score(hi).mean())]}
    else:
        fz={"status":"unsupported_nonpositive_es","mean_bounds":None}
    return {"n":n,"forecast_var":var,"forecast_es":es,"alpha":alpha,
            "strict_exceedance_count_bounds":[int((lo>var).sum()),int((hi>var).sum())],
            "weak_exceedance_count_bounds":[int((lo>=var).sum()),int((hi>=var).sum())],
            "tie_count_bounds":[int(((lo==var)&(hi==var)).sum()),int(((lo<=var)&(hi>=var)).sum())],
            "mean_pinball_bounds":[float(pin_lower.mean()),float(pin_upper.mean())],
            "mean_es_identification_moment_bounds":[float(moment(hi).mean()),float(moment(lo).mean())],
            "fz0":fz,"note":"each scalar extremum sharp under independent rectangular cell supports; not a joint vector claim"}


def mask_protocol(index:pd.Index,assets:pd.Index,*,name:str,seed:int=42) -> pd.DataFrame:
    """Predeclared masks depend only on ordinal schedule and dimensions."""
    validate_index(index,"mask clock")
    if len(index)<48 or not len(assets) or not assets.is_unique:
        raise ValueError("mask protocol needs >=48 observations and unique assets")
    mask=np.zeros((len(index),len(assets)),dtype=bool)
    if name=="intermittent_first_asset":
        mask[::4,0]=True
    elif name=="all_asset_block":
        mask[36:48,:]=True
    elif name=="seeded_scattered":
        rng=np.random.default_rng(seed)
        iid=rng.choice(mask.size,size=int(np.ceil(MISSING_PROTOCOL["scattered_fraction"]*mask.size)),replace=False)
        mask.ravel()[iid]=True
    else:
        raise ValueError("unknown predeclared missingness protocol")
    return pd.DataFrame(mask,index=index,columns=assets)


def verify_withheld_truth(observed:pd.DataFrame,truth:pd.DataFrame,weights:pd.Series,support:pd.DataFrame,
                          bounds:pd.DataFrame,*,alpha:float,var:float,es:float,
                          tail:dict,score:dict) -> dict:
    """Synthetic witness only; truth is never used to fit mask/support/bounds.

    Outside stipulated support explicitly invalidates its containment premise.
    Report actual truth, violations and comparison, not silent clipping.
    """
    if not observed.index.equals(truth.index) or not observed.columns.equals(truth.columns):
        raise ValueError("truth and partial observation labels must match")
    value=truth.to_numpy(dtype=float)
    seen=observed.to_numpy(dtype=float)
    missing=np.isnan(seen)
    if not np.isfinite(value).all() or not np.array_equal(seen[~missing],value[~missing]):
        raise ValueError("truth differs on observed cells or is nonfinite")
    lo,hi=_support(support,truth.columns)
    violations=missing&((value<lo)|(value>hi))
    count=int(violations.sum())
    w=aligned_weights(weights,truth.columns)
    loss=-(value@w)
    v,e=historical_loss_tail(-loss,alpha)
    d=loss-var
    pin=float(np.maximum(alpha*d,(alpha-1)*d).mean())
    moment=float((es-var-np.maximum(d,0)/(1-alpha)).mean())
    truth_score=(float((np.maximum(d,0)/((1-alpha)*es)+var/es+np.log(es)-1).mean()) if es>0 else None)
    current={"signed_var":v,"signed_es":e,"strict_exceedance_count":int((loss>var).sum()),
             "weak_exceedance_count":int((loss>=var).sum()),"tie_count":int((loss==var).sum()),
             "mean_pinball":pin,"mean_es_identification_moment":moment,"mean_fz0":truth_score}
    low,high=_limits(bounds)
    outside=int(((loss<low-1e-10)|(loss>high+1e-10)).sum())
    to_check=[(v,tail["signed_var_bounds"]),(e,tail["signed_es_bounds"]),
              (current["strict_exceedance_count"],score["strict_exceedance_count_bounds"]),
              (current["weak_exceedance_count"],score["weak_exceedance_count_bounds"]),
              (current["tie_count"],score["tie_count_bounds"]),
              (pin,score["mean_pinball_bounds"]),(moment,score["mean_es_identification_moment_bounds"])]
    if truth_score is not None:
        to_check.append((truth_score,score["fz0"]["mean_bounds"]))
    contained=all(a-1e-9<=x<=b+1e-9 for x,(a,b) in to_check)
    if count==0 and (outside or not contained):
        raise ArithmeticError("valid-support synthetic truth violates sharp identification bounds")
    return {"withheld_truth_metrics":current,"masked_cells":int(missing.sum()),
            "missing_truth_outside_support_cells":count,"support_valid_for_all_withheld_cells":count==0,
            "portfolio_loss_rows_outside_bounds":outside,"all_reported_scalar_truth_metrics_contained":contained,
            "containment_claim_applicable":count==0}


def run_missing_tail_study(panel_root:Path) -> dict:
    """Fixed missingness/support grid; prior-train equal-weight VaR/ES only."""
    p=MISSING_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        train=x.iloc[:p["training_observations"]]
        heldout=x.iloc[p["training_observations"]:]
        w=pd.Series(1/len(x.columns),index=x.columns)
        var,es=historical_loss_tail(train.to_numpy()@w.to_numpy(),p["alpha"])
        cases=[]
        for name in p["mask_protocols"]:
            mask=mask_protocol(heldout.index,heldout.columns,name=name,seed=p["seed"])
            partial=heldout.mask(mask)
            complete=partial.dropna(axis=0,how="any")
            cc=None
            if len(complete):
                cv,ce=historical_loss_tail(complete.to_numpy()@w.to_numpy(),p["alpha"])
                cc={"n":len(complete),"signed_var":cv,"signed_es":ce,
                    "note":"different observation denominator, not comparable full-clock estimator"}
            for support_name,(lo,hi) in p["missing_supports"].items():
                support=pd.DataFrame({"lower":lo,"upper":hi},index=heldout.columns)
                bounds=portfolio_loss_bounds(partial,w,support)
                tail=empirical_tail_identification(bounds,alpha=p["alpha"])
                score=forecast_score_identification(bounds,var=var,es=es,alpha=p["alpha"])
                witness=verify_withheld_truth(partial,heldout,w,support,bounds,alpha=p["alpha"],var=var,es=es,
                                              tail=tail,score=score)
                cases.append({"mask":name,"support":support_name,"stipulated_support":[lo,hi],
                              "heldout_dates":len(heldout),"rows_with_missing":int(mask.any(axis=1).sum()),
                              "all_assets_missing_rows":int(mask.all(axis=1).sum()),
                              "mean_daily_loss_interval_width":float((bounds.loss_upper-bounds.loss_lower).mean()),
                              "tail_identification":tail,"forecast_score_identification":score,
                              "complete_case_contrast":cc,"synthetic_truth_witness":witness})
        panels.append({"source":source,"train_start":train.index[0].isoformat(),"train_end":train.index[-1].isoformat(),
                       "heldout_start":heldout.index[0].isoformat(),"heldout_end":heldout.index[-1].isoformat(),
                       "prior_forecast":{"var":var,"es":es},"cases":cases})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic observations, artificial ordinal missingness and stipulated return boxes; no imputation, investment or real-data claim",
            "limitations":"Sharp finite-sample identification conditional on independent rectangular missing-cell supports. Supports are fixed, not learned from withheld outcomes, may be wrong; outside-support truth invalidates containment claim, even if some aggregate metrics happen to remain contained. No confidence, calibration, or joint-extrema claim; complete-case contrast uses different denominator. Forecast fixed from initial preceding 120 observations, no held-out refitting."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
