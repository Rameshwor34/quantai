"""Exploratory complete-month H4 robustness replay on existing local BTC data.

Separate from registered H4: no historical registered verdict is altered.
Retrospective revised daily observations are not a verified as-issued vintage.
Only aggregate statistics and file digests leave this workflow.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import btc_monthly_from_daily, read_btc_daily
from quantai.data.manifest import sha256_file
from quantai.portfolio.risk_family import centered_whole_block_test, holm_family
from quantai.validate.dm import diebold_mariano

H4_ROBUST_PROTOCOL={
    "models":["naive","drift","lagged_price","ar1"],
    "first_forecast_after_months":24,
    "comparison_powers":[1,2],
    "primary_inference":"two-sided DM on common full complete-month clock; Holm over all model pairs and losses",
    "block_lengths":[3,6,12],"primary_block_length":6,"bootstrap_draws":999,"seed":42,
    "family_level":.05,
    "alternate_estimation_start":"2014-01-01",
    "historical_daily_cutoffs":["2020-12-31","2026-01-15"],
    "periods":[["early","2012-01-01","2015-12-01"],
               ["middle","2016-01-01","2020-12-01"],
               ["recent","2021-01-01","2026-12-01"]],
}


def admit_monthly(monthly:pd.DataFrame) -> pd.DataFrame:
    """Consecutive complete calendar months, recomputed previous-month return."""
    required={"month","price","difficulty","ret_price","n_days"}
    if not required<=set(monthly.columns) or not len(monthly):
        raise ValueError("monthly admission requires complete calendar/price/difficulty fields")
    x=monthly.copy()
    x["month"]=pd.to_datetime(x["month"],errors="raise")
    labels=x["month"].dt.to_period("M")
    if (x.month.isna().any() or x.month.dt.tz is not None
            or not x.month.is_monotonic_increasing or not x.month.is_unique
            or not x.month.equals(labels.dt.to_timestamp())
            or (len(x)>1 and not np.all(np.diff(labels.astype("int64"))==1))):
        raise ValueError("chronology must be ordered, unique, consecutive calendar-month starts")
    if not np.array_equal(x.n_days.to_numpy(),labels.dt.days_in_month.to_numpy()):
        raise ValueError("incomplete calendar month is not admissible")
    for c in ("price","difficulty"):
        v=x[c].to_numpy(dtype=float)
        if not np.isfinite(v).all() or (v<=0).any():
            raise ValueError("price and difficulty must be finite positive")
    r=x.price.pct_change(fill_method=None).to_numpy()
    stored=x.ret_price.to_numpy(dtype=float)
    if np.isinf(stored[0]) or not np.isfinite(stored[1:]).all() or not np.allclose(stored[1:],r[1:],rtol=1e-10,atol=1e-12):
        raise ValueError("stored monthly price return does not match adjacent complete month prices")
    # The new admission has no verified preceding complete month at its first row.
    x["ret_price"]=r
    return x.reset_index(drop=True)


def audited_daily_monthly(daily:pd.DataFrame, *, cutoff:str|None=None) -> tuple[pd.DataFrame,dict]:
    """Rebuild complete months from local daily observations, cutoff BEFORE aggregation."""
    x=daily.copy()
    if cutoff is not None:
        bound=pd.Timestamp(cutoff)
        if pd.isna(bound) or bound.tz is not None or bound!=bound.normalize():
            raise ValueError("cutoff requires an inclusive calendar date")
        x=x[x.date<=bound]
    if not len(x):
        raise ValueError("no daily observations within cutoff")
    all_months=btc_monthly_from_daily(x,complete_months_only=False)
    full=admit_monthly(btc_monthly_from_daily(x,complete_months_only=True))
    excluded=all_months[~all_months.month.isin(full.month)]
    audit={"inclusive_daily_cutoff":cutoff,"admitted_daily_rows":len(x),
           "first_daily_date":x.date.min().date().isoformat(),"last_daily_date":x.date.max().date().isoformat(),
           "complete_months":len(full),"first_complete_month":full.month.iloc[0].date().isoformat(),
           "last_complete_month":full.month.iloc[-1].date().isoformat(),
           "excluded_boundary_months":[{"month":r.month.date().isoformat(),"observed_days":int(r.n_days),
                                        "calendar_days":r.month.days_in_month} for r in excluded.itertuples()]}
    return full,audit


def expanding_models(monthly:pd.DataFrame, *, start:int=24) -> pd.DataFrame:
    """All four models use identical expanding chronological training targets.

    At month t, all targets through t-1 are known; lagged-price model uses
    month t-1 simple price return, AR(1) uses t-1 log difficulty change.
    Training starts at index 2 where both lagged regressors exist.
    """
    x=admit_monthly(monthly)
    if type(start) is not int or start<14 or len(x)<=start:
        raise ValueError("expanding forecast needs >=12 complete matched regressions and an OOS month")
    y=np.diff(np.log(x.difficulty.to_numpy()),prepend=np.nan)
    r=x.ret_price.to_numpy()
    rows=[]
    for i in range(start,len(x)):
        hist=y[2:i]
        predictors={"lagged_price":r[1:i-1],"ar1":y[1:i-1]}
        forecasts={"naive":0.,"drift":float(hist.mean())}
        for key,past in predictors.items():
            matrix=np.column_stack([np.ones(len(hist)),past])
            if np.linalg.matrix_rank(matrix)<2:
                raise ValueError(f"{key} expanding regression has rank-deficient history")
            beta=np.linalg.lstsq(matrix,hist,rcond=None)[0]
            lag=r[i-1] if key=="lagged_price" else y[i-1]
            forecasts[key]=float(beta[0]+beta[1]*lag)
        rows.append({"month":x.month.iloc[i],"train_end":x.month.iloc[i-1],
                     "n_train":len(hist),"actual":float(y[i]),**forecasts})
    out=pd.DataFrame(rows).set_index("month")
    if not np.isfinite(out[["actual",*H4_ROBUST_PROTOCOL["models"]]].to_numpy()).all():
        raise ValueError("nonfinite expanding forecasts")
    return out


def model_metrics(f:pd.DataFrame) -> dict:
    return {m:{"mse":float(((f.actual-f[m])**2).mean()),"mae":float((f.actual-f[m]).abs().mean())}
            for m in H4_ROBUST_PROTOCOL["models"]}


def compare_family(f:pd.DataFrame) -> list[dict]:
    """Two-sided DM family over six fixed pairs x absolute/squared loss.

    DM is asymptotic and serial-dependence sensitive; nested expanding models
    may violate the usual reference law. Block tests are fixed sensitivity only.
    """
    rows=[]
    for a,b in itertools.combinations(H4_ROBUST_PROTOCOL["models"],2):
        e1=f.actual-f[a]
        e2=f.actual-f[b]
        for power in H4_ROBUST_PROTOCOL["comparison_powers"]:
            d=np.abs(e2.to_numpy())**power-np.abs(e1.to_numpy())**power
            constant=np.all(d==d[0])
            if constant:
                dm_p=1. if d[0]==0 else None
                dm_stat=0. if d[0]==0 else None
            elif len(d)<8:
                dm_p=dm_stat=None
            else:
                dm=diebold_mariano(e1,e2,power=power,two_sided=True)
                dm_p=float(dm.p_value) if np.isfinite(dm.p_value) else None
                dm_stat=float(dm.statistic) if np.isfinite(dm.statistic) else None
            sensitivity=[]
            for length in H4_ROBUST_PROTOCOL["block_lengths"]:
                if length>=len(d):
                    sensitivity.append({"block_len":length,"status":"insufficient_data","p_value":None})
                    continue
                bs=centered_whole_block_test(d,block_len=length,n_boot=H4_ROBUST_PROTOCOL["bootstrap_draws"],
                                             seed=H4_ROBUST_PROTOCOL["seed"])
                sensitivity.append({key:bs[key] for key in ("block_len","status","p_value","basic_interval","mean_difference")})
            primary_block=next(s for s in sensitivity if s["block_len"]==H4_ROBUST_PROTOCOL["primary_block_length"])
            rows.append({"test_id":f"{a}_vs_{b}/loss{power}","first":a,"second":b,"loss_power":power,
                         "n":len(f),"mean_loss_second_minus_first":float(d.mean()),
                         "dm_statistic":dm_stat,"dm_p_value":dm_p,"block_sensitivity":sensitivity,
                         "primary_block_p":primary_block["p_value"]})
    # Keep unsupported comparisons at p=1; never change denominator.
    dm_adj=holm_family({r["test_id"]:r["dm_p_value"] for r in rows},level=H4_ROBUST_PROTOCOL["family_level"])
    block_adj=holm_family({r["test_id"]:r["primary_block_p"] for r in rows},level=H4_ROBUST_PROTOCOL["family_level"])
    for row in rows:
        row["dm_holm"]=dm_adj[row["test_id"]]
        row["secondary_block_holm"]=block_adj[row["test_id"]]
    return rows


def period_metrics(f:pd.DataFrame) -> list[dict]:
    """Predeclared descriptive calendar slices; no retrospective best-period selection."""
    rows=[]
    for name,start,end in H4_ROBUST_PROTOCOL["periods"]:
        s=f.loc[start:end]
        rows.append({"period":name,"n":len(s),"start":start,"end":end,
                     "metrics":model_metrics(s) if len(s) else None,
                     "note":"descriptive only; no separate significance claim"})
    return rows


def _forecast_overview(f:pd.DataFrame) -> dict:
    return {"n":len(f),"oos_start":f.index[0].date().isoformat(),"oos_end":f.index[-1].date().isoformat(),
            "first_training_end":f.train_end.iloc[0].date().isoformat(),
            "last_training_end":f.train_end.iloc[-1].date().isoformat(),"metrics":model_metrics(f)}


def replay_local_h4(daily_file:Path,monthly_file:Path) -> dict:
    """Read existing files with before/after SHA verification, no source rows exported."""
    daily_sha=sha256_file(daily_file)
    monthly_sha=sha256_file(monthly_file)
    daily=read_btc_daily(daily_file)
    stored=pd.read_parquet(monthly_file)
    if sha256_file(daily_file)!=daily_sha or sha256_file(monthly_file)!=monthly_sha:
        raise ValueError("local source changed while reading")
    monthly,audit=audited_daily_monthly(daily)
    # Stored legacy monthly is compared descriptively, not silently accepted as
    # complete. A partial initial month can shift price-return warmup.
    stored=stored.copy()
    stored["month"]=pd.to_datetime(stored.month,errors="raise")
    common=monthly.merge(stored,on="month",suffixes=("_rebuilt","_stored"),validate="one_to_one")
    value_diff={c:float(np.max(np.abs(common[f"{c}_rebuilt"]/common[f"{c}_stored"]-1)))
                for c in ("price","difficulty")}
    matches=all(np.allclose(common[f"{c}_rebuilt"],common[f"{c}_stored"],rtol=1e-10,atol=1e-12)
                for c in ("price","difficulty","n_days"))
    if len(common)!=len(monthly) or not matches:
        raise ValueError("reconstructed complete-month source does not reconcile with stored overlap")
    stored_extra=stored[~stored.month.isin(monthly.month)]
    audit["stored_overlap"]={"common_months":len(common),"agree_price_difficulty_days":matches,
                             "max_relative_differences":value_diff,
                             "stored_only_months":[{"month":r.month.date().isoformat(),"n_days":int(r.n_days)}
                                                   for r in stored_extra.itertuples()]}
    start=H4_ROBUST_PROTOCOL["first_forecast_after_months"]
    f=expanding_models(monthly,start=start)
    sensitivity=[]
    for cutoff in H4_ROBUST_PROTOCOL["historical_daily_cutoffs"]:
        sub,admission=audited_daily_monthly(daily,cutoff=cutoff)
        s=expanding_models(sub,start=start)
        prefix=f.loc[s.index]
        if not np.allclose(s[["actual",*H4_ROBUST_PROTOCOL["models"]]],prefix[["actual",*H4_ROBUST_PROTOCOL["models"]]],rtol=1e-12,atol=1e-12):
            raise ArithmeticError("cutoff replay changes forecasts on common earlier dates")
        sensitivity.append({"cutoff":cutoff,"admission":admission,"overview":_forecast_overview(s),
                            "common_prefix_equal":True})
    late=monthly[monthly.month>=H4_ROBUST_PROTOCOL["alternate_estimation_start"]].reset_index(drop=True)
    late_f=expanding_models(late,start=start)
    # Match dates to distinguish origin choice from calendar composition.
    common_f=f.loc[late_f.index]
    report={"version":"1.0.0","protocol":H4_ROBUST_PROTOCOL,
            "source":{"attribution":"Coin Metrics, Inc. community data, CC BY-NC 4.0; existing local files only; aggregates only",
                      "daily_sha256":daily_sha,"monthly_sha256":monthly_sha},
            "admission":audit,"primary_overview":_forecast_overview(f),"family":compare_family(f),
            "period_sensitivity":period_metrics(f),"daily_cutoff_sensitivity":sensitivity,
            "origin_sensitivity":{"estimation_start":H4_ROBUST_PROTOCOL["alternate_estimation_start"],
                                  "late_origin":_forecast_overview(late_f),"full_origin_same_dates":_forecast_overview(common_f)},
            "limitations":"Exploratory retrospective revised data, not verified as-issued vintage or prospective validation. DM asymptotic reference and conditional whole-block inference depend on dependence assumptions; small samples and nested expanding models may violate these assumptions. Holm DM family is primary within this new robustness workflow; separate Holm block results secondary, not an alternative decision rule. No model selection, causal linkage or investment claims; registered H4 unchanged."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
