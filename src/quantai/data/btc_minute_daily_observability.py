"""UTC minute-bar calendar observability and date-label sensitivity, not source authentication."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import sha256_file

YEARS=(2012,2025)
CONVENTIONS={"start_label":0,"end_label":60}
FIELDS=("Timestamp","Open","High","Low","Close","Volume")


def read_scoped_minutes(path:Path,years=YEARS,*,chunksize=250_000) -> tuple:
    before=sha256_file(path)
    ranges=[(int(pd.Timestamp(f"{y}-01-01",tz="UTC").timestamp()),
             int(pd.Timestamp(f"{y+1}-01-01",tz="UTC").timestamp())) for y in years]
    chunks=[]
    total=invalid=0
    for c in pd.read_csv(path,usecols=list(FIELDS),chunksize=chunksize):
        total+=len(c)
        ts=pd.to_numeric(c["Timestamp"],errors="coerce")
        valid=np.isfinite(ts)&ts.eq(np.floor(ts))&ts.ge(0)&ts.mod(60).eq(0)
        invalid+=int((~valid).sum())
        scope=np.zeros(len(c),dtype=bool)
        for lo,hi in ranges:
            scope|=ts.between(lo,hi).to_numpy()
        if (scope&~valid).any():
            raise ValueError("invalid minute timestamp inside fixed study window")
        g=c.loc[scope&valid].copy()
        g["Timestamp"]=ts.loc[g.index].astype("int64")
        if len(g):
            chunks.append(g)
    if sha256_file(path)!=before:
        raise ValueError("source bytes changed during streaming")
    if not chunks:
        raise ValueError("no fixed window minute rows")
    f=pd.concat(chunks,ignore_index=True)
    if f["Timestamp"].duplicated().any() or not f["Timestamp"].is_monotonic_increasing:
        raise ValueError("duplicate or unordered scoped minute labels")
    return f,{"sha256":before,"source_rows_scanned":total,"invalid_timestamp_rows_global":invalid,"scoped_rows":len(f)}


def minute_quality(frame:pd.DataFrame) -> tuple[pd.DataFrame,dict]:
    f=frame.copy()
    ts=pd.to_numeric(f["Timestamp"],errors="coerce")
    if not np.isfinite(ts).all() or not ts.eq(np.floor(ts)).all() or not ts.ge(0).all() or not ts.mod(60).eq(0).all() or ts.duplicated().any() or not ts.is_monotonic_increasing:
        raise ValueError("invalid minute timestamp grid")
    fields=list(FIELDS[1:])
    n=f[fields].apply(pd.to_numeric,errors="coerce").astype(float)
    missing=f[fields].isna().any(axis=1)
    malformed=(f[fields].notna()&~np.isfinite(n)).any(axis=1)
    bad_price=n[fields[:-1]].le(0).any(axis=1)
    bad_volume=n["Volume"].lt(0)
    bad_range=n["Low"].gt(n[["Open","High","Close"]].min(axis=1))|n["High"].lt(n[["Open","Low","Close"]].max(axis=1))
    valid=~(missing|malformed|bad_price|bad_volume|bad_range)
    n["observed"]=True
    n["valid"]=valid
    n["zero_volume"]=valid&n["Volume"].eq(0)
    n["flat_zero_volume"]=n["zero_volume"]&n["Open"].eq(n["High"])&n["Open"].eq(n["Low"])&n["Open"].eq(n["Close"])
    n.index=pd.to_datetime(ts.astype("int64"),unit="s",utc=True)
    return n,{"rows":len(n),"missing_fields":int(missing.sum()),"malformed_nonfinite":int(malformed.sum()),
              "nonpositive_price":int(bad_price.sum()),"negative_volume":int(bad_volume.sum()),
              "ohlc_inconsistent":int(bad_range.sum()),"valid_rows":int(valid.sum()),
              "zero_volume_rows":int(n["zero_volume"].sum()),"flat_zero_volume_rows":int(n["flat_zero_volume"].sum())}


def daily_convention(frame:pd.DataFrame,year:int,convention:str) -> pd.DataFrame:
    if convention not in CONVENTIONS:
        raise ValueError("unknown bar timestamp convention")
    day_start=pd.Timestamp(f"{year}-01-01",tz="UTC")
    next_year=pd.Timestamp(f"{year+1}-01-01",tz="UTC")
    grid=pd.date_range(day_start,next_year-pd.Timedelta(minutes=1),freq="min")
    offset=pd.Timedelta(seconds=CONVENTIONS[convention])
    f=frame.reindex(grid+offset)
    days=grid.normalize()
    f.index=grid
    def count(col):
        return f[col].eq(True).groupby(days).sum()
    d=pd.DataFrame({"observed_minutes":count("observed"),"valid_minutes":count("valid"),
                    "zero_volume_minutes":count("zero_volume"),"flat_zero_minutes":count("flat_zero_volume")})
    end=f.iloc[1439::1440]
    d["endpoint_close"]=end["Close"].where(end["valid"].eq(True)).to_numpy()
    d["endpoint_positive_volume"]=(end["valid"].eq(True)&end["Volume"].gt(0)).to_numpy()
    d["complete_day"]=d["valid_minutes"].eq(1440)
    d["expected_minutes"]=1440
    return d


def _quantiles(x) -> dict:
    x=np.asarray(x,dtype=float)
    return {str(q):float(np.quantile(x,q)) if len(x) else None for q in (.5,.95,1.)}


def daily_comparison(day:pd.DataFrame,reference:pd.Series) -> dict:
    ref=reference.reindex(day.index)
    price=day["endpoint_close"]
    conditions={"endpoint_only":price.notna(),"full_valid_day":day["complete_day"]&price.notna(),
                "full_valid_day_positive_endpoint":day["complete_day"]&day["endpoint_positive_volume"]}
    out={}
    for name,mask in conditions.items():
        matched=mask&ref.notna()
        adjacent=matched&matched.shift(fill_value=False)
        p=np.log(price).diff()[adjacent]
        q=np.log(ref).diff()[adjacent]
        corr=float(p.corr(q)) if len(p)>1 and p.std()>0 and q.std()>0 else None
        if corr is not None and not np.isfinite(corr):
            corr=None
        out[name]={"supported_days":int(mask.sum()),"matched_reference_days":int(matched.sum()),
                   "matched_adjacent_returns":int(adjacent.sum()),"return_correlation":corr,
                   "absolute_log_return_gap_quantiles":_quantiles((p-q).abs()),
                   "absolute_log_price_ratio_quantiles":_quantiles((np.log(price[matched])-np.log(ref[matched])).abs())}
    return out


def read_reference(path:Path) -> tuple[pd.Series,str]:
    before=sha256_file(path)
    f=pd.read_csv(path,usecols=["time","PriceUSD"])
    if sha256_file(path)!=before:
        raise ValueError("reference changed during read")
    d=pd.to_datetime(f["time"],utc=True,errors="raise")
    if d.isna().any() or d.duplicated().any() or not d.eq(d.dt.normalize()).all():
        raise ValueError("invalid reference daily labels")
    p=pd.to_numeric(f["PriceUSD"],errors="coerce")
    if (f["PriceUSD"].notna()&~np.isfinite(p)).any() or p.dropna().le(0).any():
        raise ValueError("invalid reference price")
    return pd.Series(p.to_numpy(),index=d),before


def audit_btc_minute(path:Path,reference:Path,*,years=YEARS) -> dict:
    scoped,inventory=read_scoped_minutes(path,years)
    f,quality=minute_quality(scoped)
    ref,ref_sha=read_reference(reference)
    rows={}
    for year in years:
        d={name:daily_convention(f,year,name) for name in CONVENTIONS}
        report={}
        for name,day in d.items():
            report[name]={"calendar_days":len(day),"expected_minutes":int(day["expected_minutes"].sum()),
                          "observed_minutes":int(day["observed_minutes"].sum()),"valid_minutes":int(day["valid_minutes"].sum()),
                          "missing_minutes":int((day["expected_minutes"]-day["observed_minutes"]).sum()),
                          "malformed_or_incomplete_days":int((~day["complete_day"]).sum()),
                          "zero_volume_minutes":int(day["zero_volume_minutes"].sum()),"flat_zero_minutes":int(day["flat_zero_minutes"].sum()),
                          "zero_volume_valid_endpoints":int((day["endpoint_close"].notna()&~day["endpoint_positive_volume"]).sum()),
                          "reference_comparison":daily_comparison(day,ref)}
        a,b=d["start_label"]["endpoint_close"],d["end_label"]["endpoint_close"]
        both=a.notna()&b.notna()
        report["matched_convention_endpoints"]={"matched_days":int(both.sum()),"different_close_days":int((a[both]!=b[both]).sum()),
            "absolute_log_endpoint_ratio_quantiles":_quantiles((np.log(a[both])-np.log(b[both])).abs())}
        rows[str(year)]=report
    result={"minute_source":inventory,"scoped_quality":quality,"reference_sha256":ref_sha,"years":rows,
            "scope":"conditional start/end timestamp labels and retrospective source comparisons; no provider timestamp certification, first publication, trade fill, or verified liquidity",
            "historical_empirical_results_revalidated":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
