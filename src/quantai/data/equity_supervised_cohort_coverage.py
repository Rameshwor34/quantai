"""Observed equity feature and future-label coverage; no label values or training."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equities import spans_by_ticker
from quantai.data.equity_basis_sensitivity import _calendar, _spell_ids
from quantai.data.equity_missingness_bounds import BASIS_POLICIES
from quantai.data.equity_provenance import lineage_digest
from quantai.data.equity_reconstruction_audit import audit_reconstruction
from quantai.data.loaders import read_table
from quantai.data.manifest import sha256_file

YEARS=(2018,2025)
LOOKBACKS=(20,60)
HORIZONS=(1,5,20)


def _window_all(mask: np.ndarray, width:int, *, future=False) -> np.ndarray:
    values=mask[::-1] if future else mask
    out=np.zeros(len(values),dtype=bool)
    if width<=len(values):
        prefix=np.r_[0,np.cumsum(values,dtype=int)]
        out[width-1:]=(prefix[width:]-prefix[:-width])==width
    return out[::-1] if future else out


def cohort_masks(group:pd.DataFrame,calendar,spans,*,lookback:int,horizon:int,basis_policy:str) -> dict:
    calendar=_calendar(calendar)
    if type(lookback) is not int or type(horizon) is not int or min(lookback,horizon)<1 or basis_policy not in BASIS_POLICIES:
        raise ValueError("invalid coverage settings")
    if len(calendar)<=lookback+horizon:
        raise ValueError("calendar too short for fixed interior cohort")
    f=group.copy()
    f["date"]=pd.to_datetime(f["date"])
    if f["date"].duplicated().any() or not f["date"].isin(calendar).all():
        raise ValueError("duplicate or off-calendar source labels")
    if not f[["source_id","price_basis","identity_seam","vendor_conflict_assumed"]].notna().all().all():
        raise ValueError("missing lineage metadata")
    if not set(f["price_basis"]).issubset(BASIS_POLICIES["all_declared_and_unverified"]):
        raise ValueError("unknown source basis")
    prices=pd.to_numeric(f["close"],errors="raise")
    if not np.isfinite(prices).all() or (prices<=0).any():
        raise ValueError("invalid source close")
    f=f.set_index("date").reindex(calendar)
    present=f["close"].notna().to_numpy()
    identity=f["source_id"].astype("string").fillna("<absent>").to_numpy()
    spell=_spell_ids(calendar,spans)
    member=spell>=0
    stable=np.r_[False,(identity[1:]==identity[:-1])]&~f["identity_seam"].eq(True).to_numpy()
    same_spell=np.r_[False,(spell[1:]==spell[:-1])]&member
    clean=~f["vendor_conflict_assumed"].eq(True).to_numpy()
    basis=f["price_basis"].isin(BASIS_POLICIES[basis_policy]).to_numpy()
    position=np.arange(len(calendar))
    cohort=member&(position>=lookback)&(position+horizon<len(calendar))
    # L returns entail L+1 complete source observations, L transition checks.
    past_present=_window_all(present,lookback+1)
    past_identity=_window_all(stable,lookback)
    past_membership=_window_all(same_spell,lookback)
    past_clean=_window_all(clean,lookback+1)
    past_basis=_window_all(basis,lookback+1)
    feature_reasons=np.select([~past_present,~past_membership,~past_identity,~past_clean,~past_basis],
        ["missing_past_bar","past_membership_boundary","past_identity_boundary","past_vendor_conflict","past_basis_not_admitted"],default="feature_ready")
    feature=cohort&(feature_reasons=="feature_ready")
    # H returns entail H+1 observations, but transition boundary is checked only on future edges.
    future_present=_window_all(present,horizon+1,future=True)
    future_identity=_window_all(np.r_[stable[1:],False],horizon,future=True)
    future_membership=_window_all(np.r_[same_spell[1:],False],horizon,future=True)
    future_clean=_window_all(clean,horizon+1,future=True)
    future_basis=_window_all(basis,horizon+1,future=True)
    target_reasons=np.select([~future_present,~future_identity,~future_clean,~future_basis],
        ["missing_target_bar","target_identity_boundary","target_vendor_conflict","target_basis_not_admitted"],default="target_ready")
    target=cohort&(target_reasons=="target_ready")
    strict=target&future_membership
    return {"cohort":cohort,"feature_ready":feature,"target_ready":target,"strict_target_ready":strict,
            "feature_reasons":feature_reasons,"target_reasons":target_reasons,
            "future_membership_continuous":future_membership}


def _counts(m:dict,mask) -> dict:
    c=m["cohort"]&mask
    f=m["feature_ready"]&mask
    t=m["target_ready"]&mask
    s=m["strict_target_ready"]&mask
    return {"decision_cohort":int(c.sum()),"feature_ready":int(f.sum()),"target_ready":int(t.sum()),
            "strict_target_ready":int(s.sum()),"feature_and_target_ready":int((f&t).sum()),
            "feature_and_strict_target_ready":int((f&s).sum()),"feature_ready_target_missing":int((f&~t).sum()),
            "feature_ready_strict_only_attrition":int((f&t&~s).sum()),
            "future_spell_filter_attrition":int((t&~s).sum())}


def cohort_coverage(lineage:pd.DataFrame,membership:pd.DataFrame,calendar,*,year:int) -> dict:
    calendar=_calendar(calendar)
    calendar=calendar[calendar.year==year]
    spans=spans_by_ticker(membership)
    p=lineage.copy()
    p["date"]=pd.to_datetime(p["date"])
    p=p[p["date"].dt.year.eq(year)]
    if p.duplicated(["date","ticker"]).any() or not p["date"].isin(calendar).all():
        raise ValueError("invalid equity cohort rows")
    groups={t:g for t,g in p.groupby("ticker",sort=True)}
    empty=p.iloc[:0]
    cells={}
    month_masks={str(m):calendar.to_period("M")==m for m in calendar.to_period("M").unique()}
    for policy in BASIS_POLICIES:
        for lookback in LOOKBACKS:
            for horizon in HORIZONS:
                key=f"{policy}__L{lookback}__H{horizon}"
                totals={}
                months={}
                feature_reasons={}
                target_reasons={}
                assets=feature_assets=matched_assets=0
                for ticker,intervals in sorted(spans.items()):
                    if not any((calendar>=lo).any() and (hi is None or (calendar<=hi).any()) for lo,hi in intervals):
                        continue
                    m=cohort_masks(groups.get(ticker,empty),calendar,intervals,lookback=lookback,horizon=horizon,basis_policy=policy)
                    row=_counts(m,np.ones(len(calendar),dtype=bool))
                    assets+=int(row["decision_cohort"]>0)
                    feature_assets+=int(row["feature_ready"]>0)
                    matched_assets+=int(row["feature_and_target_ready"]>0)
                    for k,v in row.items():
                        totals[k]=totals.get(k,0)+v
                    for month, month_mask in month_masks.items():
                        t=months.setdefault(str(month),{})
                        for k,v in _counts(m,month_mask).items():
                            t[k]=t.get(k,0)+v
                    for dest,field in ((feature_reasons,"feature_reasons"),(target_reasons,"target_reasons")):
                        labels,n=np.unique(m[field][m["cohort"]],return_counts=True)
                        for label,count in zip(labels,n,strict=True):
                            dest[str(label)]=dest.get(str(label),0)+int(count)
                cells[key]={"totals":totals,"months":months,"feature_reasons":feature_reasons,"target_reasons":target_reasons,
                            "cohort_assets":assets,"feature_ready_assets":feature_assets,"matched_assets":matched_assets}
    return {"year":year,"observed_sessions":len(calendar),"cells":cells}


def audit_supervised_coverage(bundle:Path,source_root:Path) -> dict:
    admission=audit_reconstruction(bundle,source_root)
    root=Path(bundle)/"raw/real"
    lineage=read_table(root/"equities_provenance.parquet")
    membership=read_table(root/"equities_candidate_membership.parquet")
    calendar=pd.DatetimeIndex(pd.to_datetime(lineage["date"]).unique()).sort_values()
    result={"verified_source_files":admission["verified_source_files"],"metadata_sha256":admission["metadata_sha256"],
            "hashes":{n:sha256_file(root/n) for n in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json")},
            "years":[cohort_coverage(lineage,membership,calendar,year=y) for y in YEARS],
            "scope":"fixed interior observed-session decision cohorts; feature and target observability only; no actual labels, verified publication vintages, market returns or prospective training",
            "registered_defaults_changed":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
