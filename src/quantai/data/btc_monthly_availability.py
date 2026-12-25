"""BTC monthly aggregation and last-full-EOD proxy availability, not as-issued H4 evidence."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import SECONDS_PER_DAY, TWO_32
from quantai.data.crypto_completion_sensitivity import ALTERNATE, EOD, _completion
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import sha256_file

LAGS = (0, 1, 7, 30)


def read_daily(path: Path) -> tuple[pd.DataFrame, str]:
    before = sha256_file(path)
    header = pd.read_csv(path, nrows=0).columns
    fields = ("time", "PriceUSD", "HashRate", "BlkCnt")
    if not set(fields).issubset(header):
        raise ValueError("missing BTC source metrics")
    f = pd.read_csv(path, usecols=[*fields, *[c for c in (EOD, ALTERNATE) if c in header]])
    if sha256_file(path) != before:
        raise ValueError("BTC source changed during read")
    f = f.rename(columns={"time":"date","PriceUSD":"price","HashRate":"hashrate","BlkCnt":"blocks"})
    dates = pd.to_datetime(f["date"], errors="raise")
    if dates.isna().any() or dates.dt.tz is not None or not dates.eq(dates.dt.normalize()).all() or dates.duplicated().any():
        raise ValueError("invalid or duplicate daily date")
    f["date"] = dates
    for name in ("price","hashrate","blocks"):
        v = pd.to_numeric(f[name], errors="coerce")
        if (f[name].notna() & ~np.isfinite(v)).any() or (v.dropna() < 0).any():
            raise ValueError(f"invalid source metric: {name}")
        if name == "blocks" and (v.dropna() != np.floor(v.dropna())).any():
            raise ValueError("block counts must be integral")
        f[name] = v.astype(float)
    for field,key in ((EOD,"eod"),(ALTERNATE,"alternate")):
        if field not in f:
            f[field]=np.nan
        f[key+"_completion"],f[key+"_state"] = _completion(f[field],f["date"])
    return f.sort_values("date").reset_index(drop=True), before


def monthly_rows(daily: pd.DataFrame, *, start=None, end=None) -> tuple[pd.DataFrame, dict]:
    if daily.empty:
        raise ValueError("empty source")
    f = daily.set_index("date").sort_index()
    if not f.index.is_unique:
        raise ValueError("duplicate source dates")
    start = pd.Timestamp(start) if start is not None else f.index.min().to_period("M").start_time
    end = pd.Timestamp(end) if end is not None else f.index.max().to_period("M").end_time.normalize()
    if any(pd.isna(x) or x.tz is not None or x!=x.normalize() for x in (start,end)) or start>end:
        raise ValueError("invalid requested daily window")
    # Align all dates, including partial boundary months, without silently bridging rows.
    dates = pd.date_range(start.to_period("M").start_time,end.to_period("M").end_time.normalize())
    f = f.loc[start:end].reindex(dates)
    price = f["price"].gt(0)
    difficulty = f["hashrate"].gt(0)&f["blocks"].gt(0)
    both = price & difficulty
    counts = {"calendar_days":len(f),"positive_price_days":int(price.sum()),
              "positive_difficulty_input_days":int(difficulty.sum()),"joint_positive_days":int(both.sum()),
              "missing_label_days":int((~dates.isin(daily["date"])).sum()),
              "zero_price_days":int(f["price"].eq(0).sum()),"zero_hashrate_days":int(f["hashrate"].eq(0).sum()),
              "zero_block_days":int(f["blocks"].eq(0).sum())}
    counts["first_source_date"] = str(daily["date"].min().date())
    counts["last_source_date"] = str(daily["date"].max().date())
    counts["boundary_outside_source_span_days"] = int(((dates < daily["date"].min()) | (dates > daily["date"].max())).sum())
    counts["interior_missing_label_days"] = counts["missing_label_days"] - counts["boundary_outside_source_span_days"]
    counts["joint_metric_clock_states"]={str(k):int(v) for k,v in f.loc[both,"eod_state"].value_counts().items()}
    alt = f["eod_completion"].notna()&f["alternate_completion"].notna()&both
    diff = (f.loc[alt,"eod_completion"]-f.loc[alt,"alternate_completion"]).dt.total_seconds().abs()
    counts.update({"joint_metric_both_valid_clocks":int(alt.sum()),"clock_disagreements":int(diff.gt(0).sum()),
                   "absolute_clock_delta_seconds_max":float(diff.max()) if len(diff) else None})
    rows=[]
    for month,g in f.groupby(f.index.to_period("M")):
        md = difficulty.loc[g.index]
        p_ok = bool(price.loc[g.index[-1]])
        d_ok = bool(md.all())
        j_ok = bool(both.loc[g.index].all())
        # Sum of day hash-rate is proportional to summed block-weighted daily difficulty.
        d = float(g["hashrate"].sum()*1e12*SECONDS_PER_DAY/(g["blocks"].sum()*TWO_32)) if d_ok else np.nan
        if d_ok and not np.isfinite(d):
            raise ValueError("nonfinite aggregate difficulty")
        price_clock = g["eod_completion"].iloc[-1] if p_ok else pd.NaT
        d_clock = g["eod_completion"].max() if d_ok and g["eod_completion"].notna().all() else pd.NaT
        rows.append({"month":month.start_time,"calendar_days":len(g),"price_days":int(price.loc[g.index].sum()),
                     "difficulty_days":int(md.sum()),"joint_days":int(both.loc[g.index].sum()),
                     "full_joint_calendar":j_ok,"price":float(g["price"].iloc[-1]) if p_ok else np.nan,
                     "difficulty":d,"price_completion":price_clock,"difficulty_completion":d_clock})
    out = pd.DataFrame(rows)
    for name in ("price_completion", "difficulty_completion"):
        out[name] = pd.to_datetime(out[name], utc=True)
    return out,counts


def availability(monthly: pd.DataFrame) -> dict:
    f=monthly.copy()
    deadlines=(f["month"]+pd.offsets.MonthBegin(1)).dt.tz_localize("UTC")
    # All rows on a fixed continuous monthly grid; no return over a missing month.
    if len(f)>1 and not np.all(np.diff(pd.PeriodIndex(f["month"],freq="M").asi8)==1):
        raise ValueError("monthly labels must be consecutive")
    raw_price=f["price"].notna()
    raw_diff=f["difficulty"].notna()
    rows={}
    for lag in LAGS:
        deadline=deadlines+pd.Timedelta(days=lag)
        p=raw_price&f["price_completion"].notna()&f["price_completion"].le(deadline)
        d=raw_diff&f["difficulty_completion"].notna()&f["difficulty_completion"].le(deadline)
        # Prior month-end price must be available by its own earlier decision, not rescued retrospectively.
        ret=p&p.shift(fill_value=False)
        pair=ret.shift(fill_value=False)&d
        rows[str(lag)]={"month_end_price_supported":int(p.sum()),"full_month_difficulty_supported":int(d.sum()),
                        "joint_complete_calendar_both_supported": int((p&d&f["full_joint_calendar"]).sum()),
                        "both_aggregate_metrics_supported":int((p&d).sum()),
                        "adjacent_month_price_returns_supported":int(ret.sum()),
                        "lagged_price_return_current_difficulty_pairs":int(pair.sum()),
                        "price_raw_but_clock_blocked":int((raw_price&~p).sum()),
                        "difficulty_raw_but_clock_blocked":int((raw_diff&~d).sum())}
    raw_ret=raw_price&raw_price.shift(fill_value=False)
    return {"months":len(f),"raw_price_months":int(raw_price.sum()),"raw_difficulty_months":int(raw_diff.sum()),
            "raw_joint_daily_complete_months":int(f["full_joint_calendar"].sum()),
            "raw_adjacent_month_price_returns":int(raw_ret.sum()),
            "raw_lagged_price_return_current_difficulty_pairs":int((raw_ret.shift(fill_value=False)&raw_diff).sum()),
            "fixed_deadline_offsets_days":rows,
            "scope":"last-full-EOD clock proxy; prior return support at own fixed earlier decision; target difficulty assessed at its later deadline; not as-issued first publication or forecast performance"}


def compare_stored(monthly: pd.DataFrame, path: Path) -> dict:
    before=sha256_file(path)
    stored=pd.read_parquet(path)
    if sha256_file(path)!=before:
        raise ValueError("stored monthly bytes changed during read")
    stored["month"]=pd.to_datetime(stored["month"])
    if stored["month"].duplicated().any() or not stored["month"].eq(stored["month"].dt.to_period("M").dt.start_time).all():
        raise ValueError("invalid stored month labels")
    match=stored.merge(monthly,on="month",suffixes=("_stored","_reconstructed"),how="inner",validate="one_to_one")
    complete=match[match["full_joint_calendar"]]
    errors={}
    for name in ("price","difficulty"):
        a,b=complete[f"{name}_stored"],complete[f"{name}_reconstructed"]
        if not np.isfinite(a).all() or (a<=0).any():
            raise ValueError("invalid stored aggregate")
        errors[name]={"max_absolute_relative_gap":float(((a-b)/b).abs().max()) if len(complete) else None}
    return {"sha256":before,"stored_months":len(stored),"matched_months":len(match),"matched_joint_complete_months":len(complete),
            "matched_not_joint_complete_months":len(match)-len(complete),"unmatched_stored_months":len(stored)-len(match),"gaps":errors,
            "matched_incomplete_labels": [str(x.date()) for x in match.loc[~match["full_joint_calendar"],"month"]]}


def audit_btc_monthly(primary: Path, archive: Path, stored: Path) -> dict:
    daily,digest=read_daily(primary)
    other,other_digest=read_daily(archive)
    month,counts=monthly_rows(daily)
    matched=daily.merge(other,on="date",suffixes=("_a","_b"),validate="one_to_one")
    differences={n:int((~(matched[n+"_a"].eq(matched[n+"_b"])|(matched[n+"_a"].isna()&matched[n+"_b"].isna()))).sum())
                 for n in ("price","hashrate","blocks","eod_completion","alternate_completion")}
    result={"source":{"primary_sha256":digest,"archive_sha256":other_digest,"byte_identical":digest==other_digest,
                      "primary_rows":len(daily),"archive_rows":len(other),"matched_dates":len(matched),
                      "matched_value_differences":differences},
            "daily_quality":counts,"availability":availability(month),"stored_comparison":compare_stored(month,stored),
            "historical_h4_results_revalidated":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
