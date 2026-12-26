"""Capture-only current CFTC TFF 2025–26 bridge; no live or historical-as-issued claim."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from quantai.data import cftc_position_panel as historical
from quantai.data import cftc_position_source as base

RECEIPT = "cftc-fin-2025-2026-receipt.json"
RECEIPT_SHA = "7a302e262b2481ee3023d7ebf9384bcfdc94ff33e2bd72c8a63df009afe8c122"
HISTORICAL_AGGREGATE_SHA = "d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087"
CODES = historical.SELECTED
PINS = {
    2025: ("2ea0cda6395f7dd6501c27422be3763e1f2f5b41b768cfd36b871f092a07d438",
           "ba2d986c65b5ebcf47af9ee7139e99f16353426994157be14529228192b1b645",627068,2852152,626946,3686,92),
    2026: ("6764523977fba58b2ac186812642a372f00f3d21053d30413a6c0a6e655de4ab",
           "f2ec11dca423d38ffea6f204fdeb0615948932812f1bbe79e58bffb44c74e2da",753605,3625091,753483,4680,112),
}
# December 2026 official schedule is at 15:30 EST = 20:30 UTC.
# Dates 4/11 were weekly; 16/18/23 semiweekly. Do not infer the next report
# date as a fact: Dec 30 publication scheduled, observed report label unknown.
SCHEDULE = tuple(
    (datetime(2026,12,release,20,30,tzinfo=UTC),
     date(2026,12,label) if label is not None else None)
    for release,label in ((4,1),(11,8),(16,14),(18,16),(23,21),(30,None))
)


def axis(year: int) -> tuple[date, ...]:
    if year==2025:
        first,last=date(2025,1,7),date(2025,12,30)
        out={first+timedelta(days=i*7) for i in range((last-first).days//7+1)}
        out.remove(date(2025,11,11))
        out.add(date(2025,11,10))
    elif year==2026:
        first,last=date(2026,1,6),date(2026,12,8)
        out={first+timedelta(days=i*7) for i in range((last-first).days//7+1)}
        out.update(date(2026,12,d) for d in (14,16,21))
    else:
        raise ValueError("unsupported current year")
    return tuple(sorted(out))


def spec(year: int) -> base.Spec:
    sha,payload,size,expanded,compressed,rows,markets=PINS[year]
    return replace(base.SPECS[1],file=f"fut_fin_txt_{year}.zip",sha=sha,payload_sha=payload,
                   archive_bytes=size,expanded_bytes=expanded,compressed_bytes=compressed,
                   row_count=rows,market_count=markets)


def parse_current_row(raw: list[str], year: int, expected: frozenset[date]) -> base.Row:
    if len(raw)!=87:
        raise ValueError("unexpected TFF CSV width")
    day=date.fromisoformat(raw[2])
    if day.year!=year or day not in expected or raw[2]!=day.isoformat() or raw[1]!=day.strftime("%y%m%d"):
        raise ValueError("unregistered report label")
    if not base.CODE.fullmatch(raw[3]) or raw[3]!=raw[-5].strip() or raw[-1]!="FutOnly":
        raise ValueError("invalid scope or code")
    market,region,commodity=(base.text(raw[i]) for i in (4,5,6))
    if market!=raw[-4].strip() or commodity!=raw[-3].strip() or region not in {"00","01"}:
        raise ValueError("provider identity mismatch")
    oi=base.integer(raw[7])
    parts={cat:(base.integer(raw[i]),base.integer(raw[i+1]),base.integer(raw[s]))
           for cat,i,s in base.SPECS[1].categories}
    tl,ts,nl,ns=(base.integer(raw[i]) for i in range(20,24))
    parts["nonreportable"]=(nl,ns,0)
    if oi<=0 or any(v>oi for x in parts.values() for v in x) or max(tl,ts)>oi:
        raise ValueError("invalid OI or position count")
    sp=sum(p[2] for p in parts.values())
    errors=(tl-sum(p[0] for k,p in parts.items() if k!="nonreportable")-sp,
            ts-sum(p[1] for k,p in parts.items() if k!="nonreportable")-sp,
            oi-tl-nl,oi-ts-ns)
    return base.Row(day,raw[3],base.text(raw[0]),(market,region,commodity),base.text(raw[-6]),
                    oi,parts,errors,base.change(raw[24]))


def parse_archive(blob: bytes, year: int) -> list[base.Row]:
    s=spec(year)
    payload=base.unzip(blob,s)
    reader=csv.reader(io.StringIO(payload.decode("utf-8-sig")),strict=True)
    header=next(reader)
    if (len(header)!=s.width or len(set(header))!=s.width
            or hashlib.sha256("\x1f".join(header).encode()).hexdigest()!=s.header_sha):
        raise ValueError("unregistered schema")
    seen=set()
    rows=[]
    expected=frozenset(axis(year))
    for raw in reader:
        r=parse_current_row(raw,year,expected)
        key=(r.code,r.day)
        if key in seen or len(rows)>=s.row_count:
            raise ValueError("duplicate/excessive rows")
        seen.add(key)
        rows.append(r)
    if len(rows)!=s.row_count or len({r.code for r in rows})!=s.market_count or {r.day for r in rows}!=expected:
        raise ValueError("pinned coverage mismatch")
    return rows


def utc(value: str) -> datetime:
    ts=datetime.fromisoformat(value)
    if ts.tzinfo is None or ts.utcoffset()!=timedelta(0) or ts.isoformat()!=value:
        raise ValueError("canonical UTC clock required")
    return ts


def view_status(rows: list[base.Row], completed: datetime, issue: datetime) -> dict:
    if completed.tzinfo is None or completed.utcoffset()!=timedelta(0) or issue.tzinfo is None or issue.utcoffset()!=timedelta(0):
        raise ValueError("aware UTC observation/issue required")
    # Before response completion, this exact snapshot cannot be asserted
    # available; never expose row count or dates in this state.
    if issue<completed:
        return {"status":"capture_not_observed_yet"}
    if not rows:
        raise ValueError("empty current source")
    dates={r.day for r in rows}
    if max(dates)>completed.date():
        raise ValueError("future report label")
    due_at_capture=[(release,label) for release,label in SCHEDULE if release<=completed]
    if not due_at_capture:
        raise ValueError("outside pinned schedule scope")
    due,expected=due_at_capture[-1]
    later_due=any(completed<release<=issue for release,_ in SCHEDULE)
    expected_status=("schedule_report_label_unverified" if expected is None else
                     "expected_label_observed" if expected in dates else "expected_label_not_observed")
    return {"status":"captured_snapshot_refresh_required" if later_due else "captured_snapshot_available",
            "latest_observed_report_label":max(dates).isoformat(),
            "latest_schedule_due_as_of_capture":due.isoformat(),
            "latest_schedule_expected_label_status":expected_status,
            "schedule_expected_label":expected.isoformat() if expected else None,
            "archive_observation_age_calendar_days_at_capture":(completed.date()-max(dates)).days,
            "newer_release_due_since_capture":later_due,
            "source_lateness_verified":False,
            "due_schedule_labels_present":sum(label in dates for _,label in due_at_capture if label is not None),
            "due_schedule_labels_known":sum(label is not None for _,label in due_at_capture)}


def compare_intervals(rows: list[base.Row], expected: tuple[date,...]) -> dict:
    # Report only aggregate diagnostics, with separate exact interval lengths
    # and schedule regimes. Do not silently treat a semiweekly change as weekly.
    idx={d:i for i,d in enumerate(expected)}
    groups=defaultdict(Counter)
    rs=sorted(rows,key=lambda r:r.day)
    for a,b in zip(rs[:-1],rs[1:],strict=True):
        delta=(b.day-a.day).days
        phase=("pre_transition" if b.day<date(2026,12,14) else
               "transition" if a.day<date(2026,12,14) else "semiweekly")
        key=f"{phase}|{delta}d"
        stat=groups[key]
        stat["candidate"]+=1
        if idx[b.day]!=idx[a.day]+1:
            stat["missing_source_label_between"]+=1
        elif not historical.same(a,b):
            stat["noncomparable_or_unreconciled"]+=1
        elif b.provider_change is None:
            stat["published_change_missing"]+=1
        else:
            stat["compared_exact_adjacent_source_label"]+=1
            stat["published_oi_change_mismatch"]+=b.provider_change!=b.oi-a.oi
    return {k:dict(v) for k,v in sorted(groups.items())}


def year_summary(rows: list[base.Row], year: int) -> dict:
    expected=axis(year)
    groups=defaultdict(list)
    for r in rows:
        groups[r.code].append(r)
    bad=Counter(r.code for r in rows if any(r.errors))
    selected={}
    all_support=[]
    for c in CODES:
        rs=groups[c]
        if not rs:
            raise ValueError("fixed selected code missing")
        dates={r.day for r in rs if not any(r.errors)}
        all_support.append(dates)
        latest=max(expected)
        row=next((r for r in rs if r.day==latest),None)
        selected[c]={"observed_labels":len(rs),"reconciled_labels":len(dates),
                     "missing_source_labels":len(expected)-len(rs),
                     "unit_labels":sorted({r.units for r in rs}),
                     "name_labels":sorted({r.name for r in rs}),
                     "identity_triplet_count":len({r.identity for r in rs}),
                     "latest_label_status":"absent" if row is None else
                         "quarantined" if any(row.errors) else "reconciled",
                     "interval_diagnostics":compare_intervals(rs,expected)}
    dates={r.day for r in rows}
    intervals=Counter((b-a).days for a,b in zip(expected[:-1],expected[1:],strict=True))
    return {"year":year,"source_rows":len(rows),"report_labels":len(dates),"contract_codes":len(groups),
            "first_label":min(dates).isoformat(),"latest_label":max(dates).isoformat(),
            "non_tuesday_label_count":sum(d.weekday()!=1 for d in dates),
            "source_interval_day_counts":{str(k):v for k,v in sorted(intervals.items())},
            "quarantine_rows":sum(bad.values()),"quarantine_by_code":dict(bad),
            "max_abs_identity_residual_contracts":max(abs(v) for r in rows for v in r.errors),
            "selected_codes":selected,"all_four_common_reconciled_labels":len(set.intersection(*all_support))}


def receipt_bytes(current_root: Path, historical_root: Path) -> bytes:
    current_root=Path(current_root)
    # Recompute and pin the already established 2019–24 receipt, rather than
    # trust a saved summary or modify earlier methodology.
    hist_raw=historical.receipt_bytes(historical_root)
    hist_pin=hashlib.sha256(hist_raw).hexdigest()
    if hist_pin!=HISTORICAL_AGGREGATE_SHA:
        raise ValueError("historical reference aggregate changed")
    hist=json.loads(hist_raw)["results"]
    capture=json.loads(base.pinned(current_root/RECEIPT,RECEIPT_SHA,4096))
    if len(capture)!=2:
        raise ValueError("current source receipt shape")
    summaries={}
    provenance={}
    snapshots={}
    clocks={}
    for i,year in enumerate((2025,2026)):
        s=spec(year)
        ent=capture[i]
        if (set(ent)!={"year","source","request_start_utc","response_complete_utc","status","bytes","sha256"}
                or ent["year"]!=year or ent["source"]!="https://www.cftc.gov/files/dea/history/"+s.file
                or ent["sha256"]!=s.sha or ent["bytes"]!=s.archive_bytes or ent["status"]!=200):
            raise ValueError("capture receipt source mismatch")
        start,complete=utc(ent["request_start_utc"]),utc(ent["response_complete_utc"])
        if not start<=complete or start.date()!=date(2026,12,26) or complete.date()!=start.date():
            raise ValueError("invalid capture clock")
        rows=parse_archive(base.pinned(current_root/s.file,s.sha,4_000_000),year)
        summaries[str(year)]=year_summary(rows,year)
        provenance[str(year)]={**ent,"payload_sha256":s.payload_sha,"header_sha256":s.header_sha}
        snapshots[year]=rows
        clocks[year]=complete
    latest=clocks[2026]
    current=snapshots[2026]
    # Synthetic query clocks around actual response capture and future scheduled
    # refresh, not fabricated historical prospective decisions.
    clock_checks={
        "before_observation":view_status(current,latest,latest-timedelta(microseconds=1)),
        "at_observation":view_status(current,latest,latest),
        "one_microsecond_after_observation":view_status(current,latest,latest+timedelta(microseconds=1)),
        "next_tentative_release_due_stale_snapshot":view_status(current,latest,SCHEDULE[-1][0]),
    }
    comparison={}
    for year,r in hist["annual"].items():
        comparison[year]={"report_labels":r["report_labels"],"contract_codes":r["contract_codes"],
                          "quarantine_rows":r["identity_quarantine_rows"],
                          "all_four_common_reconciled_labels":r["all_four_common_reconciled_observation_labels"],
                          "selected_codes":{code:{"observed_labels":v["observed"],"reconciled_labels":v["reconciled"],
                              "unit_labels":v["provider_unit_labels"],"identity_triplet_count":v["distinct_identity_triplets"]}
                              for code,v in r["selected"].items()}}
    for year,r in summaries.items():
        comparison[year]={k:r[k] for k in ("report_labels","contract_codes","quarantine_rows","all_four_common_reconciled_labels")}
        comparison[year]["selected_codes"]={code:{k:v[k] for k in (
            "observed_labels","reconciled_labels","unit_labels","identity_triplet_count")}
            for code,v in r["selected_codes"].items()}
    result={
        "schema":"quantai-cftc-current-capture-2026-bridge-v1",
        "status":"official archive captured now; local aggregate only, not a live feed",
        "sources":{"official_index":base.INDEX,"terms":base.TERMS,"schedule":base.SCHEDULE,
                   "schedule_change":base.SCHEDULE_CHANGE,"receipt_sha256":RECEIPT_SHA,
                   "historical_reference_aggregate_sha256":hist_pin,"current_archives":provenance,
                   "rights":"conditional-review; acknowledge CFTC and assess possible third-party rights"},
        "protocol":{"actual_source":"futures-only TFF 2025/2026 history archive captured 2026-12-26",
            "current_coverage_is_not_verified_real_time_feed":True,
            "historical_reference":"exact 2019–24 local recomputation; no historical availability emulation in this bridge",
            "capture_gate":"before exact response completion, not observed; at/after completion, observed snapshot only",
            "schedule_note":"published tentative calendar, not original release receipt; December 16 transition to Monday/Wednesday labels, next scheduled December 30 no inferred as-of label",
            "schedule_expected_mapping_assumption":"December release dates inferred as-of labels under stated weekly/semiweekly cadence and compared to captured labels",
            "weekly_vs_semiweekly":"exact adjacent original source-label changes stratified by interval and phase, neither annualized nor treated as seven-day changes",
            "units":"provider contract units per code, no pooling/notional/price/return",
            "scope":"latest-label code coverage/reconciliation only; no raw open interest snapshot or trading signal"},
        "current_years":summaries,"chronological_coverage":comparison,
        "current_snapshot_clock_checks":clock_checks,
        "claims":{"historical_as_issued":False,"actual_release_times_verified":False,
            "source_late_verified":False,"live_feed":False,"forecast_or_edge":False,
            "orders_authorized":False,"commercial_clearance":False,"raw_rows_exported":False},
    }
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
