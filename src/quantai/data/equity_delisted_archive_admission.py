"""Delisted archive admission and future-label diagnostics, not terminal proceeds evidence."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equities import spans_by_ticker
from quantai.data.equity_basis_sensitivity import _calendar, _spell_ids
from quantai.data.equity_provenance import lineage_digest
from quantai.data.equity_reconstruction_audit import audit_reconstruction
from quantai.data.loaders import read_table
from quantai.data.manifest import sha256_file

RAW_FIELDS=("TICKER","DATE","OPEN","HIGH","LOW","CLOSE","ADJ_CLOSE","VOLUME")
ARCHIVE_NAME=re.compile(r"([A-Z0-9.\-]+)_(\d{8})_(\d{8})_ARANDKEI\.csv(\.csv)?$")
# No opaque engineered feature is admitted by default, even if apparently lagged.
ALLOWED_RAW_FIELDS=frozenset(RAW_FIELDS)


def parse_filename(name:str) -> dict:
    match=ARCHIVE_NAME.fullmatch(name)
    if not match:
        raise ValueError("unrecognized archive filename")
    ticker,first,last,double=match.groups()
    first,last=(pd.to_datetime(t,format="%Y%m%d",errors="raise") for t in (first,last))
    return {"ticker":ticker,"filename_first":str(first.date()),"filename_last":str(last.date()),
            "filename_reversed":bool(first>last),"double_csv_suffix":bool(double)}


def raw_fields_only(frame:pd.DataFrame) -> pd.DataFrame:
    if not ALLOWED_RAW_FIELDS.issubset(frame.columns):
        raise ValueError("missing explicit raw observation fields")
    return frame.loc[:,list(RAW_FIELDS)].copy()


def inspect_archive(path:Path) -> tuple[pd.DataFrame,dict]:
    before=sha256_file(path)
    filename=parse_filename(path.name)
    frame=pd.read_csv(path)
    if sha256_file(path)!=before:
        raise ValueError("delisted archive file changed during read")
    f=raw_fields_only(frame)
    if f.empty or f["TICKER"].isna().any() or not f["TICKER"].eq(filename["ticker"]).all():
        raise ValueError("filename and row ticker conflict")
    dates=pd.to_datetime(f["DATE"].astype(str),format="%Y%m%d",errors="raise")
    if dates.isna().any() or dates.duplicated().any() or not dates.is_monotonic_increasing:
        raise ValueError("duplicate or unordered archive date")
    f["DATE"]=dates
    numeric=f[list(RAW_FIELDS[2:])].apply(pd.to_numeric,errors="coerce").astype(float)
    missing=f[list(RAW_FIELDS[2:])].isna().any(axis=1)
    malformed=(f[list(RAW_FIELDS[2:])].notna()&~np.isfinite(numeric)).any(axis=1)
    nonpositive=numeric[list(RAW_FIELDS[2:-1])].le(0).any(axis=1)
    bad_volume=numeric["VOLUME"].lt(0)
    bad_range=numeric["LOW"].gt(numeric[["OPEN","HIGH","CLOSE"]].min(axis=1))|numeric["HIGH"].lt(numeric[["OPEN","LOW","CLOSE"]].max(axis=1))
    valid=~(missing|malformed|nonpositive|bad_volume|bad_range)
    first,last=dates.iloc[0],dates.iloc[-1]
    endpoints=(str(first.date())==filename["filename_first"] and str(last.date())==filename["filename_last"])
    ratio=(np.log(numeric.loc[valid,"ADJ_CLOSE"])-np.log(numeric.loc[valid,"CLOSE"])).abs()
    future_fields={}
    for name in frame.columns:
        if name.startswith("DATE_"):
            supplied=frame[name].notna()
            value=pd.to_datetime(frame[name].astype(str).where(supplied),format="%Y%m%d",errors="coerce")
            future_fields[name]={"supplied":int(supplied.sum()),"unparseable":int((supplied&value.isna()).sum()),
                                 "future_date_references":int(value.gt(dates).sum())}
    remaining=frame.get("DAYS_TO_DELISTING",pd.Series(np.nan,index=frame.index))
    remaining=pd.to_numeric(remaining,errors="coerce")
    expected=np.arange(len(frame)-1,-1,-1)
    matches=remaining.eq(expected)
    report={"sha256":before,**filename,"rows":len(f),"actual_first":str(first.date()),"actual_last":str(last.date()),
            "filename_endpoints_match":bool(endpoints),"missing_fields":int(missing.sum()),"malformed_nonfinite":int(malformed.sum()),
            "nonpositive_price":int(nonpositive.sum()),"invalid_volume":int(bad_volume.sum()),"ohlc_inconsistent":int(bad_range.sum()),
            "valid_rows":int(valid.sum()),"zero_volume_valid_rows":int((valid&numeric["VOLUME"].eq(0)).sum()),
            "adjusted_vs_close_different_valid_rows":int(ratio.gt(1e-12).sum()),
            "absolute_log_adjusted_close_ratio_max":float(ratio.max()) if len(ratio) else None,
            "excluded_engineered_columns":sorted(set(frame.columns)-ALLOWED_RAW_FIELDS),
            "days_to_delisting_present":int(remaining.notna().sum()),
            "days_to_delisting_matches_remaining_row_ordinal":int(matches.sum()),
            "days_to_delisting_matches_inclusive_remaining_rows":int(remaining.eq(expected+1).sum()),
            "days_to_delisting_first":float(remaining.iloc[0]) if pd.notna(remaining.iloc[0]) else None,
            "days_to_delisting_last":float(remaining.iloc[-1]) if pd.notna(remaining.iloc[-1]) else None,
            "derived_date_field_diagnostics":future_fields}
    # Matching date endpoints only certifies filename consistency, not identity or legal event.
    f["valid_raw"]=valid
    return f,report


def exact_coverage(files:dict,reports:dict,membership:pd.DataFrame,lineage:pd.DataFrame,calendar) -> dict:
    calendar=_calendar(calendar)
    spans=spans_by_ticker(membership)
    lineage=lineage.copy()
    lineage["date"]=pd.to_datetime(lineage["date"])
    if lineage.duplicated(["ticker","date"]).any():
        raise ValueError("duplicate reconstruction keys")
    overlap=sorted(set(files)&set(spans))
    all_expected=all_missing=0
    original={t:pd.DatetimeIndex(g["date"]) for t,g in lineage.groupby("ticker")}
    rows=[]
    for ticker,intervals in sorted(spans.items()):
        member=_spell_ids(calendar,intervals)>=0
        present=calendar.isin(original.get(ticker,pd.DatetimeIndex([])))
        all_expected+=int(member.sum())
        all_missing+=int((member&~present).sum())
        if ticker not in files:
            continue
        report=reports[ticker]
        f=files[ticker]
        eligible=bool(report["filename_endpoints_match"] and not report["filename_reversed"] and not report["double_csv_suffix"])
        covered=calendar.isin(pd.DatetimeIndex(f.loc[f["valid_raw"],"DATE"]))
        raw_matches=int((member&covered).sum())
        missing_matches=int((member&~present&covered).sum())
        rows.append({"ticker":ticker,"member_calendar_slots":int(member.sum()),"literal_raw_bar_matches":raw_matches,
                     "literal_missing_bar_matches":missing_matches,"structurally_consistent_missing_matches":missing_matches if eligible else 0,
                     "issuer_identity_verified":False,"adjustment_basis_independently_verified":False})
    return {"candidate_tickers":len(spans),"archive_tickers":len(files),"literal_ticker_overlap":overlap,
            "expected_member_slots":all_expected,"missing_member_slots":all_missing,
            "literal_missing_matches":sum(r["literal_missing_bar_matches"] for r in rows),
            "structurally_consistent_missing_matches":sum(r["structurally_consistent_missing_matches"] for r in rows),
            "fully_admitted_missing_matches":0,"overlap_diagnostics":rows}


def audit_delisted(bundle:Path,source_root:Path,archive:Path) -> dict:
    admitted=audit_reconstruction(bundle,source_root)
    root=Path(bundle)/"raw/real"
    lineage=read_table(root/"equities_provenance.parquet")
    membership=read_table(root/"equities_candidate_membership.parquet")
    calendar=pd.DatetimeIndex(pd.to_datetime(lineage["date"]).unique()).sort_values()
    files={}
    reports={}
    other={}
    for path in sorted(Path(archive).iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower()!=".csv":
            other[path.name]=sha256_file(path)
            continue
        identity=parse_filename(path.name)
        ticker=identity["ticker"]
        if ticker in reports:
            raise ValueError("ambiguous duplicate archive ticker")
        try:
            f,r=inspect_archive(path)
        except ValueError as exc:
            # Quarantine structurally invalid files, preserving their original mass and identity in the audit.
            before=sha256_file(path)
            raw=pd.read_csv(path)
            if sha256_file(path)!=before or "changed during read" in str(exc):
                raise ValueError("archive file changed during read") from exc
            labels=raw.get("TICKER",pd.Series(None,index=raw.index,dtype=object))
            reports[ticker]={**identity,"sha256":before,"rows":len(raw),"status":"quarantined",
                             "blocked_reason":str(exc),"filename_ticker_mismatch_rows":int((~labels.eq(ticker)).sum()),
                             "missing_ticker_rows":int(labels.isna().sum())}
            continue
        files[ticker]=f
        reports[ticker]={**r,"status":"structurally_inspected"}
    if not reports:
        raise ValueError("no delisted archive files")
    result={"verified_source_files":admitted["verified_source_files"],"metadata_sha256":admitted["metadata_sha256"],
            "reconstruction_input_hashes":{n:sha256_file(root/n) for n in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json")},
            "archive_reports":reports,"other_archive_file_hashes":other,
            "coverage":exact_coverage(files,reports,membership,lineage,calendar),
            "archive_filename_tickers":len(reports),"quarantined_files":sum(r["status"]=="quarantined" for r in reports.values()),
            "all_filename_literal_candidate_overlap":sorted(set(reports)&set(membership["ticker"])),
            "scope":"literal ticker/date and structural admission only; all engineered columns excluded, source issuer identity/adjustment/publication unverified, last recorded row is not legal delisting or terminal proceeds",
            "registered_defaults_changed":False}
    result["aggregate_sha256"]=lineage_digest(result)
    return result
