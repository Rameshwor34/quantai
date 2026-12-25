"""Retrospective prior-residual interval calibration for monthly BTC difficulty.

Intervals are empirical residual heuristics under temporal dependence, not
exchangeable conformal guarantees or prospective price/mining forecasts.
Registered H4 remains separate; export aggregate results only.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import read_btc_daily
from quantai.data.manifest import sha256_file
from quantai.mine.h4_robustness import H4_ROBUST_PROTOCOL, audited_daily_monthly, expanding_models
from quantai.validate.inputs import finite_vector, validate_index

INTERVAL_PROTOCOL={
    "models":H4_ROBUST_PROTOCOL["models"],
    "forecast_warmup_months":24,"calibration_minimum":24,
    "calibration_modes":["rolling","expanding"],
    "interval_methods":["signed_equal_tail","absolute_symmetric"],
    "nominal_levels":[.80,.90],
    "periods":H4_ROBUST_PROTOCOL["periods"],
    "daily_cutoffs":H4_ROBUST_PROTOCOL["historical_daily_cutoffs"],
    "comparison_reference":"drift","comparison_block_len":6,"comparison_draws":500,"seed":42,
}


def empirical_quantile(values,probability:float) -> float:
    """Inverse empirical CDF: rank ceil(p*n), clamped to observed support."""
    v=finite_vector(values,"calibration residuals")
    if not len(v) or not np.isfinite(probability) or not 0<=probability<=1:
        raise ValueError("nonempty residuals and probability in [0,1] required")
    return float(np.sort(v)[max(0,min(len(v)-1,math.ceil(probability*len(v))-1))])


def residual_intervals(
    forecasts:pd.DataFrame, *, model:str, nominal:float, method:str,
    mode:str, calibration_minimum:int=24,
) -> pd.DataFrame:
    """Calibrate only realized errors from earlier forecast dates.

    Fixed minimum makes every model/method share the evaluation clock.
    Rolling uses exactly the last calibration_minimum errors; expanding uses
    every earlier error. The current error and future data never update the
    current interval. This has no distribution-free coverage promise.
    """
    validate_index(forecasts.index,"forecast labels")
    if not isinstance(forecasts.index,pd.DatetimeIndex) or len(forecasts)<2:
        raise ValueError("forecast interval calibration requires dated observations")
    if not np.all(np.diff(forecasts.index.to_period("M").asi8)==1):
        raise ValueError("forecast dates must be consecutive monthly observations")
    if model not in forecasts or "actual" not in forecasts or "train_end" not in forecasts:
        raise ValueError("missing model forecast or actual/training witness")
    if not (forecasts.train_end.to_numpy()<forecasts.index.to_numpy()).all():
        raise ValueError("forecasts must have strictly past training ends")
    if (method not in {"signed_equal_tail","absolute_symmetric"} or mode not in {"rolling","expanding"}
            or type(calibration_minimum) is not int or not 2<=calibration_minimum<len(forecasts)
            or not np.isfinite(nominal) or not 0<nominal<1):
        raise ValueError("invalid residual calibration protocol")
    actual=finite_vector(forecasts.actual,"actual")
    point=finite_vector(forecasts[model],"point forecast")
    error=actual-point
    rows=[]
    tail=(1-nominal)/2
    for i in range(calibration_minimum,len(error)):
        first=i-calibration_minimum if mode=="rolling" else 0
        residual=error[first:i]
        if method=="signed_equal_tail":
            lower_offset=empirical_quantile(residual,tail)
            upper_offset=empirical_quantile(residual,1-tail)
        else:
            q=empirical_quantile(np.abs(residual),nominal)
            lower_offset,upper_offset=-q,q
        rows.append((point[i],point[i]+lower_offset,point[i]+upper_offset,actual[i],forecasts.index[first],
                     forecasts.index[i-1],len(residual)))
    out=pd.DataFrame(rows,index=forecasts.index[calibration_minimum:],
                     columns=["point","lower","upper","actual","calibration_start","calibration_end","n_calibration"])
    out.attrs.update(nominal=nominal,model=model,method=method,mode=mode)
    return out


def interval_scores(intervals:pd.DataFrame,*,nominal:float) -> pd.DataFrame:
    """Central interval score and two endpoint pinball losses, lower is better."""
    validate_index(intervals.index,"intervals")
    if not len(intervals) or not np.isfinite(nominal) or not 0<nominal<1:
        raise ValueError("nonempty intervals and nominal in (0,1) required")
    if intervals.attrs.get("nominal",nominal)!=nominal:
        raise ValueError("interval nominal level does not match scoring level")
    lower,upper,actual=(finite_vector(intervals[c],c) for c in ("lower","upper","actual"))
    if (lower>upper).any():
        raise ValueError("interval lower endpoint exceeds upper")
    alpha=1-nominal
    loerr=actual-lower
    hierr=actual-upper
    width=upper-lower
    low_pin=np.maximum((alpha/2)*loerr,(alpha/2-1)*loerr)
    high_pin=np.maximum((1-alpha/2)*hierr,-alpha/2*hierr)
    score=width+2/alpha*(np.maximum(-loerr,0)+np.maximum(hierr,0))
    return pd.DataFrame({"width":width,"interval_score":score,"lower_pinball":low_pin,
                         "upper_pinball":high_pin,"below":actual<lower,"above":actual>upper,
                         "lower_tie":actual==lower,"upper_tie":actual==upper},index=intervals.index)


def calibration_summary(intervals:pd.DataFrame, *, nominal:float) -> dict:
    """Closed-interval coverage, strict tail misses and endpoint ties."""
    s=interval_scores(intervals,nominal=nominal)
    n=len(s)
    below=int(s.below.sum())
    above=int(s.above.sum())
    return {"n":n,"nominal":nominal,"covered_count":n-below-above,
            "empirical_coverage":(n-below-above)/n,"coverage_minus_nominal":(n-below-above)/n-nominal,
            "below_count":below,"above_count":above,"below_rate":below/n,"above_rate":above/n,
            "lower_ties":int(s.lower_tie.sum()),"upper_ties":int(s.upper_tie.sum()),
            "mean_width":float(s.width.mean()),"mean_interval_score":float(s.interval_score.mean()),
            "mean_lower_pinball":float(s.lower_pinball.mean()),"mean_upper_pinball":float(s.upper_pinball.mean())}


def matched_interval_comparison(first:pd.DataFrame,second:pd.DataFrame,*,nominal:float,
                                block_len:int=6,draws:int=500,seed:int=42) -> dict:
    """Paired score differences conditional on fixed interval streams.

    First-minus-second; negative favours first. Circular moving-block percentile
    interval is descriptive, not simultaneous inference or a winner rule.
    """
    if not first.index.equals(second.index) or not first.actual.equals(second.actual):
        raise ValueError("matched intervals require identical dates and realized targets")
    a=interval_scores(first,nominal=nominal)
    b=interval_scores(second,nominal=nominal)
    n=len(a)
    if type(block_len) is not int or not 1<=block_len<n or type(draws) is not int or draws<1:
        raise ValueError("invalid paired block settings")
    d=(a[["interval_score","lower_pinball","upper_pinball"]]
       -b[["interval_score","lower_pinball","upper_pinball"]]).to_numpy()
    rng=np.random.default_rng(seed)
    starts=rng.integers(0,n,size=(draws,math.ceil(n/block_len)))
    ids=((starts[:,:,None]+np.arange(block_len))%n).reshape(draws,-1)[:,:n]
    means=d[ids].mean(axis=1)
    intervals=np.quantile(means,[.025,.975],axis=0)
    return {"n":n,"block_len":block_len,"draws":draws,
            "mean_first_minus_second":dict(zip(("interval_score","lower_pinball","upper_pinball"),map(float,d.mean(axis=0)),strict=True)),
            "descriptive_percentile_interval":{m:list(map(float,intervals[:,j]))
                                               for j,m in enumerate(("interval_score","lower_pinball","upper_pinball"))}}


def _grid(forecasts:pd.DataFrame) -> dict[tuple,pd.DataFrame]:
    p=INTERVAL_PROTOCOL
    return {(model,mode,method,level):residual_intervals(
        forecasts,model=model,nominal=level,method=method,mode=mode,
        calibration_minimum=p["calibration_minimum"])
        for model in p["models"] for mode in p["calibration_modes"]
        for method in p["interval_methods"] for level in p["nominal_levels"]}


def run_local_interval_audit(daily_file:Path,monthly_file:Path) -> dict:
    """Read original local sources only, confirm cutoff prefixes and last-row mutation."""
    p=INTERVAL_PROTOCOL
    daily_sha=sha256_file(daily_file)
    monthly_sha=sha256_file(monthly_file)
    daily=read_btc_daily(daily_file)
    stored=pd.read_parquet(monthly_file)
    if sha256_file(daily_file)!=daily_sha or sha256_file(monthly_file)!=monthly_sha:
        raise ValueError("local source changed during read")
    monthly,admission=audited_daily_monthly(daily)
    stored["month"]=pd.to_datetime(stored.month,errors="raise")
    common=monthly.merge(stored,on="month",suffixes=("_rebuilt","_stored"),validate="one_to_one")
    if len(common)!=len(monthly) or not all(np.allclose(common[f"{c}_rebuilt"],common[f"{c}_stored"],rtol=1e-10,atol=1e-12)
                                           for c in ("price","difficulty","n_days")):
        raise ValueError("stored monthly overlap does not reconcile")
    admission["stored_common_months"]=len(common)
    admission["stored_only_months"]=int((~stored.month.isin(monthly.month)).sum())
    f=expanding_models(monthly,start=p["forecast_warmup_months"])
    grid=_grid(f)
    rows=[]
    pairs=[]
    for (model,mode,method,level),values in grid.items():
        periods=[]
        for name,start,end in p["periods"]:
            sub=values.loc[start:end]
            periods.append({"period":name,"n":len(sub),"summary":calibration_summary(sub,nominal=level) if len(sub) else None})
        rows.append({"model":model,"mode":mode,"method":method,"nominal":level,
                     "evaluation_start":values.index[0].date().isoformat(),"evaluation_end":values.index[-1].date().isoformat(),
                     "first_calibration_end":values.calibration_end.iloc[0].date().isoformat(),
                     "last_calibration_end":values.calibration_end.iloc[-1].date().isoformat(),
                     "min_calibration_n":int(values.n_calibration.min()),"max_calibration_n":int(values.n_calibration.max()),
                     "summary":calibration_summary(values,nominal=level),"periods":periods})
        if model!=p["comparison_reference"]:
            paired=matched_interval_comparison(values,grid[p["comparison_reference"],mode,method,level],
                                               nominal=level,block_len=p["comparison_block_len"],
                                               draws=p["comparison_draws"],seed=p["seed"])
            pairs.append({"first":model,"second":p["comparison_reference"],"mode":mode,"method":method,"nominal":level,**paired})
    cutoff_witnesses=[]
    for cutoff in p["daily_cutoffs"]:
        m,a=audited_daily_monthly(daily,cutoff=cutoff)
        prefix=_grid(expanding_models(m,start=p["forecast_warmup_months"]))
        for key,v in prefix.items():
            pd.testing.assert_frame_equal(v,grid[key].loc[v.index],check_exact=False,rtol=1e-12,atol=1e-12)
        cutoff_witnesses.append({"cutoff":cutoff,"admission":a,"prefix_match":True,"n_interval_rows":len(next(iter(prefix.values())))})
    # Change the last realized price/difficulty at issue time. No forecast or
    # interval endpoint for that observation may move; its actual value must.
    mutated=monthly.copy()
    mutated.loc[mutated.index[-1],"price"]*=2
    mutated.loc[mutated.index[-1],"difficulty"]*=1.5
    mutated["ret_price"]=mutated.price.pct_change(fill_method=None)
    changed=_grid(expanding_models(mutated,start=p["forecast_warmup_months"]))
    for key,v in grid.items():
        q=changed[key]
        pd.testing.assert_frame_equal(v.drop(columns="actual"),q.drop(columns="actual"),check_exact=False,rtol=1e-12,atol=1e-12)
        if np.isclose(v.actual.iloc[-1],q.actual.iloc[-1]):
            raise ArithmeticError("mutation did not affect the intended realized outcome")
    report={"version":"1.0.0","protocol":p,"source":{"daily_sha256":daily_sha,"monthly_sha256":monthly_sha,
                "attribution":"Coin Metrics, Inc. community data CC BY-NC 4.0; local retrospective data; aggregate only"},
            "admission":admission,"point_forecast_months":len(f),"rows":rows,"matched_comparisons":pairs,
            "cutoff_witnesses":cutoff_witnesses,"last_realization_mutation_endpoints_unchanged":True,
            "limitations":"Empirical order-statistic residual intervals, no exchangeable conformal or prospective coverage guarantee. Prior expanding-model errors and regime dependence are not iid. Nominal labels are targets; small calibration tails and nested model dependence limit precision. Comparisons and block intervals unadjusted descriptive, no winning model selected. Registered H4 unchanged; no investment claims."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
