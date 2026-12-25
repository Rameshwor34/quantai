"""Annual SPY holdings weight observability, no authenticated effective date or tracking returns."""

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

YEARS=tuple(range(2017,2026))
MAPPINGS=("exact","slash_to_dot")


def annual_weights(frame:pd.DataFrame,mapping:str) -> tuple[pd.Series,dict]:
    if mapping not in MAPPINGS:
        raise ValueError("unknown ticker mapping")
    f=frame.loc[:,["Ticker","Weight"]].copy()
    if not f["Ticker"].map(lambda t:isinstance(t,str) and bool(t) and t==t.strip()).all():
        raise ValueError("invalid annual ticker label")
    w=pd.to_numeric(f["Weight"],errors="raise").astype(float)
    if not np.isfinite(w).all() or w.lt(0).any() or w.gt(100).any():
        raise ValueError("reported percentage weights must be finite in [0,100]")
    if mapping=="slash_to_dot":
        f["Ticker"]=f["Ticker"].str.replace("/",".",regex=False)
    duplicates=f["Ticker"].duplicated(keep=False)
    total=float(w.sum())
    if not np.isfinite(total) or total<=0:
        raise ValueError("annual total reported mass must be positive")
    usable=pd.Series(w[~duplicates].to_numpy(),index=f.loc[~duplicates,"Ticker"])
    return usable,{"raw_rows":len(f),"reported_weight_total":total,"residual_to_100":100-total,
                   "zero_weight_rows":int(w.eq(0).sum()),"ambiguous_duplicate_groups":int(f.loc[duplicates,"Ticker"].nunique()),
                   "ambiguous_duplicate_rows":int(duplicates.sum()),"ambiguous_duplicate_weight":float(w[duplicates].sum()),
                   "unambiguous_rows":len(usable),"unambiguous_weight":float(usable.sum()),
                   "mapping_changed_rows":int((frame["Ticker"]!=f["Ticker"]).sum())}


def _summary(x:np.ndarray,denominator:float) -> dict:
    return {"sessions":len(x),"min_weight":float(x.min()) if len(x) else None,
            "mean_weight":float(x.mean()) if len(x) else None,"max_weight":float(x.max()) if len(x) else None,
            "mean_fraction_total_reported":float(x.mean()/denominator) if len(x) and denominator>0 else None}


def weight_coverage(weights:pd.Series,denominator:float,lineage:pd.DataFrame,membership:pd.DataFrame,calendar) -> dict:
    calendar=_calendar(calendar)
    spans=spans_by_ticker(membership)
    if not weights.index.is_unique or not np.isfinite(weights).all() or (weights<0).any() or not np.isfinite(denominator) or denominator<weights.sum()-1e-9:
        raise ValueError("invalid reported weight denominator")
    f=lineage.copy()
    f["date"]=pd.to_datetime(f["date"])
    f=f[f["date"].isin(calendar)]
    if f.duplicated(["date","ticker"]).any():
        raise ValueError("duplicate lineage labels")
    groups={t:g.set_index("date") for t,g in f.groupby("ticker")}
    counters={k:np.zeros(len(calendar)) for k in ("member_weight","observed_weight","positive_volume_weight","observed_member_weight",
        "same_source_adjacent_weight","same_source_member_adjacent_weight","strict_basis_observed_weight","strict_basis_adjacent_weight")}
    priced_names=0.
    for ticker,w in weights.items():
        spell=_spell_ids(calendar,spans.get(ticker,[]))
        member=spell>=0
        counters["member_weight"]+=w*member
        if ticker not in groups:
            continue
        g=groups[ticker].reindex(calendar)
        observed=g["close"].notna().to_numpy()
        if observed.any():
            priced_names+=w
        positive=observed&g["volume"].gt(0).to_numpy()
        ident=g["source_id"].astype("string").fillna("<missing>").to_numpy()
        stable=np.r_[False,ident[1:]==ident[:-1]]&~g["identity_seam"].eq(True).to_numpy()
        clean=~g["vendor_conflict_assumed"].eq(True).to_numpy()
        adjacent=observed&np.r_[False,observed[:-1]]&stable&clean&np.r_[False,clean[:-1]]
        same_spell=member&np.r_[False,spell[1:]==spell[:-1]]
        strict=g["price_basis"].isin(BASIS_POLICIES["strict_provider_declared_adjusted"]).to_numpy()
        counters["observed_weight"]+=w*observed
        counters["positive_volume_weight"]+=w*positive
        counters["observed_member_weight"]+=w*(observed&member)
        counters["same_source_adjacent_weight"]+=w*adjacent
        counters["same_source_member_adjacent_weight"]+=w*(adjacent&same_spell)
        counters["strict_basis_observed_weight"]+=w*(observed&strict)
        counters["strict_basis_adjacent_weight"]+=w*(adjacent&strict&np.r_[False,strict[:-1]])
    result={"static_any_priced_name_weight":float(priced_names),
            "static_any_priced_name_fraction":float(priced_names/denominator) if denominator>0 else None,
            "daily":{}}
    for k,x in counters.items():
        support=x[1:] if "adjacent" in k else x
        result["daily"][k]=_summary(support,denominator)
    result["daily"]["unobserved_or_ambiguous_weight"]=_summary(denominator-counters["observed_weight"],denominator)
    return result


def audit_spy_weights(bundle:Path,source_root:Path,holdings:Path) -> dict:
    admitted=audit_reconstruction(bundle,source_root)
    root=Path(bundle)/"raw/real"
    lineage=read_table(root/"equities_provenance.parquet")
    membership=read_table(root/"equities_candidate_membership.parquet")
    calendar=pd.DatetimeIndex(pd.to_datetime(lineage["date"]).unique()).sort_values()
    reports={}
    for year in YEARS:
        path=Path(holdings)/f"{year-1}.csv"
        before=sha256_file(path)
        annual=pd.read_csv(path)
        if sha256_file(path)!=before:
            raise ValueError("annual source bytes changed during read")
        days=calendar[calendar.year==year]
        if not len(days):
            raise ValueError("missing fixed study year calendar")
        group=lineage[pd.to_datetime(lineage["date"]).dt.year.eq(year)]
        row={"source_file":path.name,"source_sha256":before,"observed_sessions":len(days)}
        for mapping in MAPPINGS:
            w,q=annual_weights(annual,mapping)
            row[mapping]={"holdings_quality":q,**weight_coverage(w,q["reported_weight_total"],group,membership,days)}
        reports[str(year)]=row
    result={"years":reports,"verified_source_files":admitted["verified_source_files"],"metadata_sha256":admitted["metadata_sha256"],
            "input_hashes":{n:sha256_file(root/n) for n in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json")},
            "scope":"previous annual filename convention only, not authenticated snapshot date, weights or historical publication. Duplicate labels excluded without redistributing mass; zero reported weights retained; no index replication, verified liquidity or returns.",
            "historical_empirical_results_revalidated":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
