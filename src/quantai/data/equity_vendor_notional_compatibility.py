"""Matched equity price/volume-basis compatibility, not certified adjustment or liquidity."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equities import RENAMES, SYMBOL_PERIODS, spans_by_ticker
from quantai.data.equity_basis_sensitivity import _calendar, _spell_ids
from quantai.data.equity_provenance import lineage_digest
from quantai.data.equity_reconstruction_audit import audit_reconstruction
from quantai.data.loaders import read_table
from quantai.data.manifest import sha256_file

START = pd.Timestamp("2016-01-01")
END = pd.Timestamp("2017-12-31")
SAMPLE_SIZE = 40


def source_rows(frame: pd.DataFrame, calendar, *, ohlc: bool) -> tuple[pd.DataFrame, dict]:
    calendar = _calendar(calendar)
    fields = ["close","volume"] + (["open","high","low"] if ohlc else [])
    f = frame.loc[:,["date",*fields]].copy()
    f["date"] = pd.to_datetime(f["date"], errors="raise")
    idx = pd.DatetimeIndex(f["date"])
    if idx.hasnans or idx.tz is not None or not idx.equals(idx.normalize()) or not idx.is_unique:
        raise ValueError("invalid or duplicate source date labels")
    f = f[f["date"].between(calendar[0],calendar[-1])].set_index("date")
    numeric = f.apply(pd.to_numeric,errors="coerce").astype(float)
    missing = f.isna().any(axis=1)
    malformed = (f.notna()&~np.isfinite(numeric)).any(axis=1)
    price_fields = [c for c in fields if c!="volume"]
    bad_price = numeric[price_fields].le(0).any(axis=1)
    volume = numeric["volume"]
    bad_volume = volume.lt(0)|volume.ne(np.floor(volume))
    inconsistent = pd.Series(False,index=f.index)
    if ohlc:
        inconsistent = numeric["low"].gt(numeric[["open","close","high"]].min(axis=1))|numeric["high"].lt(numeric[["open","close","low"]].max(axis=1))
    valid = ~(missing|malformed|bad_price|bad_volume|inconsistent)
    on_calendar = f.index.isin(calendar)
    counts = {"in_window_source_rows":len(f),"off_calendar_rows":int((~on_calendar).sum()),
              "missing_fields":int(missing.sum()),"malformed_nonfinite":int(malformed.sum()),
              "nonpositive_price":int(bad_price.sum()),"invalid_reported_volume":int(bad_volume.sum()),
              "ohlc_range_inconsistent":int(inconsistent.sum()),
              "valid_calendar_rows":int((valid&on_calendar).sum())}
    return numeric.loc[valid&on_calendar,["close","volume"]].reindex(calendar),counts


def _q(values) -> dict:
    array=np.asarray(values,dtype=float)
    if not np.isfinite(array).all():
        raise ValueError("nonfinite ratio diagnostic")
    return {str(q):float(np.quantile(array,q)) if len(array) else None for q in (.05,.5,.95,1.)}


def matched_compatibility(a: pd.DataFrame,b: pd.DataFrame,calendar,spans) -> tuple[dict,dict]:
    calendar=_calendar(calendar)
    spell=_spell_ids(calendar,spans)
    a,b=a.reindex(calendar),b.reindex(calendar)
    member=spell>=0
    obs_a=a["close"].notna().to_numpy()&member
    obs_b=b["close"].notna().to_numpy()&member
    both=obs_a&obs_b
    pos=both&a["volume"].gt(0).to_numpy()&b["volume"].gt(0).to_numpy()
    p=np.log(a["close"])-np.log(b["close"])
    v=np.log(a["volume"].where(a["volume"].gt(0)))-np.log(b["volume"].where(b["volume"].gt(0)))
    product=p+v
    prev=np.r_[False,both[:-1]]
    same=np.r_[False,spell[1:]==spell[:-1]]
    ap=both&prev&same
    av=pos&np.r_[False,pos[:-1]]&same
    dp=p.diff()
    dv=v.diff()
    arrays={"log_price_ratio":p[both].to_numpy(),"log_positive_volume_ratio":v[pos].to_numpy(),
            "log_close_volume_product_ratio":product[pos].to_numpy(),
            "adjacent_log_price_ratio_change":dp[ap].to_numpy(),
            "adjacent_log_volume_ratio_change":dv[av].to_numpy(),
            "adjacent_log_product_ratio_change":(dp+dv)[av].to_numpy()}
    summary={"expected_member_sessions":int(member.sum()),"primary_only":int((obs_a&~obs_b).sum()),
             "secondary_only":int((obs_b&~obs_a).sum()),"neither":int((member&~obs_a&~obs_b).sum()),
             "both":int(both.sum()),"both_positive_volume":int(pos.sum()),
             "both_any_zero_volume":int((both&~pos).sum()),
             "adjacent_same_spell_matched_prices":int(ap.sum()),"adjacent_same_spell_positive_volumes":int(av.sum())}
    return summary,arrays


def summarize_arrays(arrays: dict) -> dict:
    out={k:{"count":len(v),"signed_quantiles":_q(v),"absolute_quantiles":_q(np.abs(v)),
            "above_abs_log_2":int((np.abs(v)>np.log(2)).sum()),
            "above_abs_log_1p05":int((np.abs(v)>np.log(1.05)).sum())} for k,v in arrays.items()}
    p=arrays["log_price_ratio"]
    v=arrays["log_positive_volume_ratio"]
    # Price and positive-volume vectors have different supports. Only product and volume align exactly.
    product=arrays["log_close_volume_product_ratio"]
    paired_price=product-v
    opposite=(np.sign(paired_price)*np.sign(v))<0
    out["large_opposite_sign_level_ratios"]={"positive_volume_matches":len(v),
        "price_and_volume_both_above_abs_log_2_opposite":int((opposite&(np.abs(paired_price)>np.log(2))&(np.abs(v)>np.log(2))).sum()),
        "price_and_volume_both_above_abs_log_2_opposite_product_within_log_1p05":
            int((opposite&(np.abs(paired_price)>np.log(2))&(np.abs(v)>np.log(2))&(np.abs(product)<=np.log(1.05))).sum()),
        "all_matched_price_rows":len(p)}
    return out


def audit_vendor_notional(bundle:Path,source_root:Path) -> dict:
    admission=audit_reconstruction(bundle,source_root)
    root=Path(bundle)/"raw/real"
    meta=json.loads((root/"equities_provenance.json").read_text(encoding="utf-8"))
    inventory=meta["inputs"]
    lineage=read_table(root/"equities_provenance.parquet")
    calendar=pd.DatetimeIndex(pd.to_datetime(lineage["date"]).unique()).sort_values()
    calendar=calendar[(calendar>=START)&(calendar<=END)]
    if not len(calendar):
        raise ValueError("fixed observed calendar empty")
    membership=read_table(root/"equities_candidate_membership.parquet")
    spans=spans_by_ticker(membership)
    sample=sorted(spans,key=lambda t:lineage_digest({"seed":42,"ticker":t}))[:SAMPLE_SIZE]
    rows=[]
    totals={}
    pooled={}
    for ticker in sample:
        expected = int((_spell_ids(calendar,spans[ticker])>=0).sum())
        if ticker in SYMBOL_PERIODS or ticker in RENAMES:
            rows.append({"ticker":ticker,"status":"identity_mapping_excluded","expected_member_sessions":expected})
            continue
        akey="yahoo:"+ticker.replace(".","-")
        bkey="kaggle:"+ticker.lower().replace(".","-")
        if akey not in inventory or bkey not in inventory:
            rows.append({"ticker":ticker,"status":"missing_source_inventory","expected_member_sessions":expected,"primary":akey in inventory,"secondary":bkey in inventory})
            continue
        a=read_table(Path(source_root)/inventory[akey]["path"])
        b=pd.read_csv(Path(source_root)/inventory[bkey]["path"])
        b=b.rename(columns={n:n.lower() for n in b.columns})
        a,qa=source_rows(a,calendar,ohlc=False)
        b,qb=source_rows(b,calendar,ohlc=True)
        counts,arrays=matched_compatibility(a,b,calendar,spans[ticker])
        rows.append({"ticker":ticker,"status":"matched_source_pair","primary_quality":qa,"secondary_quality":qb,**counts})
        for k,n in counts.items():
            totals[k]=totals.get(k,0)+n
        for k,v in arrays.items():
            pooled.setdefault(k,[]).extend(v.tolist())
    default_keys=("log_price_ratio","log_positive_volume_ratio","log_close_volume_product_ratio",
                  "adjacent_log_price_ratio_change","adjacent_log_volume_ratio_change","adjacent_log_product_ratio_change")
    aggregate=summarize_arrays({k:np.array(pooled.get(k,[])) for k in default_keys})
    result={"verified_source_files":admission["verified_source_files"],"metadata_sha256":admission["metadata_sha256"],
            "input_hashes":{n:sha256_file(root/n) for n in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json")},
            "calendar_first":str(calendar[0].date()),"calendar_last":str(calendar[-1].date()),"calendar_sessions":len(calendar),
            "sample_seed":42,"sample":rows,"matched_pair_totals":totals,"ratio_diagnostics":aggregate,
            "scope":"exact-name source proxies; archives are unverified adjustment bases; ratios are not corporate-action truth, market prices or verified dollar liquidity",
            "historical_empirical_results_revalidated":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
