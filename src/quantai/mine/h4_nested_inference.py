"""Clark-West nested H4 forecast sensitivity, separate from registered H4.

Tests are approximate and rely on nested-model forecast-comparison assumptions;
finite-sample synthetic controls do not validate the real BTC reference law.
Retrospective complete-month data are not an as-issued forecast vintage.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta, norm

from quantai.data.coinmetrics import read_btc_daily
from quantai.data.manifest import sha256_file
from quantai.mine.h4_robustness import admit_monthly, audited_daily_monthly
from quantai.portfolio.risk_family import holm_family

NESTED_PROTOCOL={
    "start_after_months":24,"late_origin":"2014-01-01",
    "pairs":[["drift","lagged_price"],["drift","ar1"],["ar1","ar1_price"]],
    "hac_lags":[0,3,6],"primary_lag":3,"family_level":.05,
    "synthetic_months":189,"synthetic_seeds":list(range(24)),
    "synthetic_price_ar":.30,"synthetic_price_innovation_bound":.12,
    "synthetic_difficulty_ar":.40,"synthetic_difficulty_drift":.02,
    "synthetic_difficulty_innovation_bound":.07,"synthetic_price_coefficients":{"null":0.,"planted":.35},
}


def nested_expanding_forecasts(monthly:pd.DataFrame,*,start:int=24) -> pd.DataFrame:
    """Four models, exactly matched expanding training targets from index 2."""
    x=admit_monthly(monthly)
    if type(start) is not int or start<14 or len(x)<=start:
        raise ValueError("nested forecasts need >=12 matched training targets and OOS")
    y=np.diff(np.log(x.difficulty.to_numpy()),prepend=np.nan)
    r=x.ret_price.to_numpy()
    out=[]
    for i in range(start,len(x)):
        hist=y[2:i]
        price=r[1:i-1]
        ar=y[1:i-1]
        one=np.ones(len(hist))
        designs={"drift":(one[:,None],np.array([1.])),
                 "lagged_price":(np.column_stack([one,price]),np.array([1.,r[i-1]])),
                 "ar1":(np.column_stack([one,ar]),np.array([1.,y[i-1]])),
                 "ar1_price":(np.column_stack([one,ar,price]),np.array([1.,y[i-1],r[i-1]]))}
        row={"month":x.month.iloc[i],"train_end":x.month.iloc[i-1],
             "n_train":len(hist),"actual":float(y[i])}
        for key,(design,predictor) in designs.items():
            if np.linalg.matrix_rank(design)<design.shape[1]:
                raise ValueError(f"rank-deficient nested training design: {key}")
            coefficient=np.linalg.lstsq(design,hist,rcond=None)[0]
            row[key]=float(predictor@coefficient)
        out.append(row)
    result=pd.DataFrame(out).set_index("month")
    if not np.isfinite(result[["actual","drift","lagged_price","ar1","ar1_price"]].to_numpy()).all():
        raise ValueError("nonfinite nested forecasts")
    return result


def clark_west_adjusted(actual,restricted,expanded,*,lag:int) -> dict:
    """One-sided adjusted MSPE differential with explicit Bartlett HAC.

    d_t = (y-r)^2 - (y-u)^2 + (r-u)^2. Positive mean favours expanded
    model in adjusted sense, not necessarily smaller raw realized MSPE.
    Constant nonzero adjusted differential has undefined HAC reference.
    No zero-variance floor or automatic lag selection is injected.
    """
    from quantai.validate.inputs import paired_vectors

    y,r=paired_vectors(actual,restricted,("actual","restricted"))
    y2,u=paired_vectors(actual,expanded,("actual","expanded"))
    if not np.array_equal(y,y2):
        raise ValueError("nested forecasts require same actual vector")
    n=len(y)
    if n<8 or type(lag) is not int or not 0<=lag<n-1:
        raise ValueError("HAC lag must be fixed and smaller than n-1; >=8 paired observations")
    er=y-r
    eu=y-u
    raw=er**2-eu**2
    adjustment=(r-u)**2
    d=raw+adjustment
    mean=float(d.mean())
    xc=d-mean
    var=float(xc@xc/n)
    for k in range(1,lag+1):
        var+=2*(1-k/(lag+1))*float(xc[k:]@xc[:-k]/n)
    # Bartlett kernel is PSD; tiny negative roundoff may be set to zero.
    tolerance=1e-12*max(float(xc@xc/n),1e-30)
    if var<-tolerance:
        raise ArithmeticError("negative HAC variance beyond numerical tolerance")
    var=max(0.,var)
    if np.all(d==0):
        status="identical_adjusted_loss"
        statistic=0.
        p=1.
    elif var<=1e-30:
        status="degenerate_hac"
        statistic=p=None
    else:
        status="computed"
        statistic=mean/np.sqrt(var/n)
        p=float(norm.sf(statistic))
    return {"n":n,"lag":lag,"status":status,"raw_mse_restricted":float(np.mean(er**2)),
            "raw_mse_expanded":float(np.mean(eu**2)),"raw_mse_difference":float(raw.mean()),
            "raw_mae_difference":float(np.mean(np.abs(er)-np.abs(eu))),
            "adjustment_mean":float(adjustment.mean()),"adjusted_mean":mean,"hac_long_run_variance":var,
            "cw_statistic":float(statistic) if statistic is not None else None,"one_sided_p":p}


def nested_family(forecasts:pd.DataFrame) -> dict:
    """Fixed three comparisons, Holm primary lag, alternative lags descriptive."""
    if not forecasts.index.is_unique or not forecasts.index.is_monotonic_increasing:
        raise ValueError("nested forecast clock must be ordered and unique")
    if not (forecasts.train_end.to_numpy()<forecasts.index.to_numpy()).all():
        raise ValueError("forecast training dates must strictly precede targets")
    p=NESTED_PROTOCOL
    rows=[]
    for restricted,expanded in p["pairs"]:
        tests=[clark_west_adjusted(forecasts.actual,forecasts[restricted],forecasts[expanded],lag=lag)
               for lag in p["hac_lags"]]
        primary=next(x for x in tests if x["lag"]==p["primary_lag"])
        rows.append({"test_id":f"{restricted}_vs_{expanded}","restricted":restricted,
                     "expanded":expanded,"primary":primary,"lag_sensitivity":tests})
    adjusted=holm_family({r["test_id"]:r["primary"]["one_sided_p"] for r in rows},level=p["family_level"])
    for row in rows:
        row["holm"]=adjusted[row["test_id"]]
    return {"n":len(forecasts),"evaluation_start":forecasts.index[0].date().isoformat(),
            "evaluation_end":forecasts.index[-1].date().isoformat(),"comparisons":rows,
            "scope":"three predeclared primary CW comparisons, alternative HAC lags descriptive only"}


def synthetic_monthly_control(seed:int,scenario:str) -> pd.DataFrame:
    """Fixed bounded DGP with conditional incremental price coefficient.

    Difficulty changes have AR(1) coefficient .4 in BOTH null/planted, so
    calibration refers only to AR1→AR1+price, not drift→AR1. Price returns
    are independent innovations passed through their own AR process.
    """
    p=NESTED_PROTOCOL
    if seed not in p["synthetic_seeds"] or scenario not in p["synthetic_price_coefficients"]:
        raise ValueError("synthetic control uses only frozen seeds/scenarios")
    n=p["synthetic_months"]
    rng=np.random.default_rng(seed)
    xp=rng.uniform(-p["synthetic_price_innovation_bound"],p["synthetic_price_innovation_bound"],n)
    ep=rng.uniform(-p["synthetic_difficulty_innovation_bound"],p["synthetic_difficulty_innovation_bound"],n)
    price_ret=np.zeros(n)
    y=np.zeros(n)
    coef=p["synthetic_price_coefficients"][scenario]
    for i in range(1,n):
        price_ret[i]=p["synthetic_price_ar"]*price_ret[i-1]+xp[i]
        y[i]=p["synthetic_difficulty_drift"]+p["synthetic_difficulty_ar"]*y[i-1]+coef*price_ret[i-1]+ep[i]
    price=100*np.cumprod(1+price_ret)
    difficulty=100*np.exp(np.cumsum(y))
    dates=pd.date_range("2010-01-01",periods=n,freq="MS")
    x=pd.DataFrame({"month":dates,"price":price,"difficulty":difficulty,"n_days":dates.days_in_month})
    x["ret_price"]=x.price.pct_change(fill_method=None)
    return x


def synthetic_calibration() -> dict:
    """Descriptive rejection frequencies on exactly specified controlled DGPs."""
    p=NESTED_PROTOCOL
    rows=[]
    for scenario,coef in p["synthetic_price_coefficients"].items():
        per_seed=[]
        for seed in p["synthetic_seeds"]:
            f=nested_expanding_forecasts(synthetic_monthly_control(seed,scenario),start=p["start_after_months"])
            cw=clark_west_adjusted(f.actual,f.ar1,f.ar1_price,lag=p["primary_lag"])
            per_seed.append(cw)
        valid=[r for r in per_seed if r["one_sided_p"] is not None]
        k=sum(r["one_sided_p"]<p["family_level"] for r in valid)
        n=len(valid)
        interval=[float(beta.ppf(.025,k,n-k+1)) if k else 0.,
                  float(beta.ppf(.975,k+1,n-k)) if k<n else 1.] if n else None
        rows.append({"scenario":scenario,"true_incremental_price_coefficient":coef,
                     "seeds":len(per_seed),"valid_tests":n,"raw_rejection_count":k,
                     "raw_rejection_fraction":k/n if n else None,"conditional_binomial_interval":interval,
                     "mean_raw_mspe_difference":float(np.mean([r["raw_mse_difference"] for r in per_seed])),
                     "mean_adjusted_difference":float(np.mean([r["adjusted_mean"] for r in per_seed])),
                     "raw_smaller_mspe_count":sum(r["raw_mse_difference"]>0 for r in per_seed)})
    return {"pairs":"AR1 versus AR1+lagged price only","rows":rows,
            "scope":"24 independent fixed seeds per specified DGP, conditional descriptive rejection frequencies, not general calibration or real-data significance"}


def run_nested_h4_study(daily_file:Path,monthly_file:Path) -> dict:
    """Actual existing local BTC data reconstructed complete-month; aggregate only."""
    p=NESTED_PROTOCOL
    daily_sha=sha256_file(daily_file)
    monthly_sha=sha256_file(monthly_file)
    daily=read_btc_daily(daily_file)
    stored=pd.read_parquet(monthly_file)
    if sha256_file(daily_file)!=daily_sha or sha256_file(monthly_file)!=monthly_sha:
        raise ValueError("local BTC input changed during read")
    monthly,audit=audited_daily_monthly(daily)
    stored["month"]=pd.to_datetime(stored.month,errors="raise")
    common=monthly.merge(stored,on="month",suffixes=("_rebuilt","_stored"),validate="one_to_one")
    if len(common)!=len(monthly) or not all(np.allclose(common[f"{c}_rebuilt"],common[f"{c}_stored"],rtol=1e-10,atol=1e-12)
                                           for c in ("price","difficulty","n_days")):
        raise ValueError("reconstructed source does not reconcile stored overlap")
    audit["stored_common_months"]=len(common)
    audit["stored_only_months"]=int((~stored.month.isin(monthly.month)).sum())
    f=nested_expanding_forecasts(monthly,start=p["start_after_months"])
    # Mutate last realized price and difficulty; never change forecasts for
    # the last observed target (or any earlier observation).
    changed=monthly.copy()
    changed.loc[changed.index[-1],"price"]*=2
    changed.loc[changed.index[-1],"difficulty"]*=1.5
    changed["ret_price"]=changed.price.pct_change(fill_method=None)
    q=nested_expanding_forecasts(changed,start=p["start_after_months"])
    pd.testing.assert_frame_equal(f.drop(columns="actual"),q.drop(columns="actual"),
                                  check_exact=False,rtol=1e-12,atol=1e-12)
    if np.isclose(f.actual.iloc[-1],q.actual.iloc[-1]):
        raise ArithmeticError("mutation did not change realized final target")
    late=monthly[monthly.month>=p["late_origin"]].reset_index(drop=True)
    late_f=nested_expanding_forecasts(late,start=p["start_after_months"])
    report={"version":"1.0.0","protocol":p,
            "source":{"daily_sha256":daily_sha,"monthly_sha256":monthly_sha,
                      "attribution":"Coin Metrics, Inc. community data CC BY-NC 4.0, existing local files; aggregate only"},
            "admission":audit,"primary":nested_family(f),"last_realization_mutation_forecasts_unchanged":True,
            "origin_sensitivity":{"late_origin":nested_family(late_f),
                                  "full_origin_on_same_dates":nested_family(f.loc[late_f.index])},
            "controlled_synthetic":synthetic_calibration(),
            "limitations":"Exploratory approximate one-sided Clark-West nested-MSPE sensitivity with fixed Bartlett HAC lags. Validity depends on nested forecast assumptions, dependence and sample size; synthetic controls are limited and not evidence for real DGP. Raw MSPE/MAE differences are distinct from adjusted tests. Holm primary three-pair family; alternate lags/origins descriptive separate sensitivity, no winner or prospective/causal claim, registered H4 unchanged."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
