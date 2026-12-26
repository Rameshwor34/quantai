"""Pinned 2019–24 CFTC TFF longitudinal coverage and retrospective OI baseline."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from quantai.data import cftc_position_source as base

YEARS = tuple(range(2019, 2025))
SELECTED = ("099741", "133741", "133742", "13874A")
CORE = ("099741", "133741", "13874A")
LAGS = (4, 8, 14)
SCALE = 100_000_000  # integer ticks per percentage point
MIN_N = 20
RECEIPT = "cftc-fin-2019-2023-receipt.json"
RECEIPT_SHA = "d0313db77752b315d10647889eb3372e5d78d898cfa11de6dc8cf0ac6abfbfc4"
# Source metadata inspected from the actual captured binary files; no inferred ZIP names.
PINS = {
    2019: ("631b31880d513072aa50d63117c896184dd35db3cc8fcdd6debd80197ee7a661",
           "934a8228be26d86afdb2c70abfdc42ea97ce9332f36b64a64886c5baf38e072b",454803,1952019,454681,2518,56),
    2020: ("c90d98d94db708772d669f263fb8061c75f8a7f681ba231fb21247e5c9798e6b",
           "3102ecd8b1881fb12200634bc2e78147d3c6d892103fad418fc660c1bdaf3ed1",430721,1820370,430599,2345,56),
    2021: ("5c929991038c70ae2501661b6d442b9e784d3c29d3166ceac2e21b45ac93d56a",
           "d8db22865a0249c88a6b0cf98162d87ed6f3d8d34cc9a0597b35c81f4b80c34f",466549,2023386,466427,2603,60),
    2022: ("94c9c1fdee9dfbe377a09923ddfe26b88d3460605dd076081f221ad367d88601",
           "7c309cb76da8bf432e1a347e5bfde169bcac31cec4e9e33742cf3a078328bb3b",494559,2105659,494437,2719,64),
    2023: ("43c3dbdd4d01fceefad5e457003751cdc0974c7cf46097b322e26e9e2fe44d7a",
           "04cd2349c25819a374b85f4d3e47b21b38ca1e9b1cc46700b1b6d1f1152417ab",506931,2173118,506809,2809,65),
}


@lru_cache(maxsize=6)
def axis(year: int) -> tuple[date, ...]:
    if year not in YEARS:
        raise ValueError("unregistered year")
    first = date(year,1,1)
    dates = {first+timedelta(days=n) for n in range((date(year+1,1,1)-first).days)
             if (first+timedelta(days=n)).weekday()==1}
    if year==2019:
        dates.remove(date(2019,1,1))
    if year==2020:
        dates.remove(date(2020,12,22))
        dates.add(date(2020,12,21))
    if year==2023:
        dates.remove(date(2023,7,4))
        dates.add(date(2023,7,3))
    return tuple(sorted(dates))


@lru_cache(maxsize=6)
def spec(year: int) -> base.Spec:
    template=base.SPECS[1]
    if year==2024:
        return template
    sha,payload,size,expanded,compressed,rows,markets=PINS[year]
    return replace(template,file=f"fut_fin_txt_{year}.zip",sha=sha,payload_sha=payload,
                   archive_bytes=size,expanded_bytes=expanded,compressed_bytes=compressed,
                   row_count=rows,market_count=markets)


def parse_row(raw: list[str], year: int) -> base.Row:
    # Same pinned TFF schema as prior 2024 source admission; only registered
    # date axis differs. Retain actual report date rather than normalizing it.
    s=spec(year)
    if len(raw)!=s.width:
        raise ValueError("unexpected CSV width")
    day=date.fromisoformat(raw[2])
    if day not in axis(year) or raw[2]!=day.isoformat() or raw[1]!=day.strftime("%y%m%d"):
        raise ValueError("report date mismatch")
    code=raw[3]
    if not base.CODE.fullmatch(code) or code!=raw[-5].strip() or raw[-1]!="FutOnly":
        raise ValueError("invalid contract or report scope")
    market,region,commodity=(base.text(raw[i]) for i in (4,5,6))
    if market!=raw[-4].strip() or commodity!=raw[-3].strip() or region not in {"00","01"}:
        raise ValueError("inconsistent provider identity")
    name,units=base.text(raw[0]),base.text(raw[-6])
    oi=base.integer(raw[7])
    parts={cat:(base.integer(raw[i]),base.integer(raw[i+1]),base.integer(raw[spread]))
           for cat,i,spread in s.categories}
    tl,ts,nl,ns=(base.integer(raw[i]) for i in range(20,24))
    parts["nonreportable"]=(nl,ns,0)
    if oi<=0 or any(v>oi for x in parts.values() for v in x) or max(tl,ts)>oi:
        raise ValueError("invalid category/OI")
    sp=sum(p[2] for p in parts.values())
    err=(tl-sum(p[0] for k,p in parts.items() if k!="nonreportable")-sp,
         ts-sum(p[1] for k,p in parts.items() if k!="nonreportable")-sp,
         oi-tl-nl,oi-ts-ns)
    return base.Row(day,code,name,(market,region,commodity),units,oi,parts,err,base.change(raw[24]))


def parse_year(blob: bytes, year: int) -> list[base.Row]:
    s=spec(year)
    payload=base.unzip(blob,s)
    reader=csv.reader(io.StringIO(payload.decode("utf-8-sig")),strict=True)
    header=next(reader)
    if (len(header)!=s.width or len(set(header))!=s.width
            or hashlib.sha256("\x1f".join(header).encode()).hexdigest()!=s.header_sha):
        raise ValueError("unexpected CSV schema")
    rows=[]
    seen=set()
    for raw in reader:
        r=parse_row(raw,year)
        key=(r.code,r.day)
        if key in seen or len(rows)>=s.row_count:
            raise ValueError("duplicate or excessive contract/date")
        seen.add(key)
        rows.append(r)
    if len(rows)!=s.row_count or len({r.code for r in rows})!=s.market_count or {r.day for r in rows}!=set(axis(year)):
        raise ValueError("pinned year coverage mismatch")
    return rows


def same(a: base.Row, b: base.Row) -> bool:
    return (a.code,a.identity,a.units)==(b.code,b.identity,b.units) and not any(a.errors) and not any(b.errors)


def percent(a: base.Row,b: base.Row) -> int:
    if not same(a,b) or (b.day-a.day).days!=7 or a.oi<=0 or b.oi<=0:
        raise ValueError("noncomparable weekly pair")
    return round(Fraction((b.oi-a.oi)*100*SCALE,a.oi))


def completed_week(panel: dict[date,base.Row], target: date) -> tuple[str, tuple[int,dict[int,int]]|None]:
    # Issue = target date 00:00 UTC. Strictly earlier proxy availability
    # at report date + L calendar days, midnight UTC. Exact dates, no as-of
    # fallback. 4d -> prior week; 8d -> two weeks prior; 14d -> three weeks.
    # Joint support across lags includes all five consecutive actual labels.
    dates=[target-timedelta(days=7*i) for i in range(5)]
    if any(d not in panel for d in dates):
        return "missing_exact_week_chain",None
    rs=[panel[d] for d in dates]
    if not all(same(a,b) for a,b in zip(rs[1:],rs[:-1],strict=True)):
        return "noncomparable_chain",None
    target_move=percent(rs[1],rs[0])
    predictions={}
    for lag in LAGS:
        k=lag//7+1
        if not dates[k]+timedelta(days=lag)<target:
            raise ValueError("lookahead")
        if dates[k-1]+timedelta(days=lag)<target:
            raise ValueError("incorrect most recent proxy")
        predictions[lag]=percent(rs[k+1],rs[k])
    return "supported",(target_move,predictions)


def errors(rows: list[tuple[int,dict[int,int]]]) -> dict:
    if len(rows)<MIN_N:
        return {"labels":len(rows),"suppressed":True}
    zero=sum(abs(y) for y,_ in rows)
    return {"labels":len(rows),"suppressed":False,
            "zero_change_mae_ticks":round(Fraction(zero,len(rows))),
            "lagged_change_mae_ticks":{str(lag):round(Fraction(sum(abs(y-p[lag]) for y,p in rows),len(rows))) for lag in LAGS},
            "lagged_minus_zero_absolute_error_total_ticks":{str(lag):sum(abs(y-p[lag]) for y,p in rows)-zero for lag in LAGS}}


def study(all_rows: list[base.Row]) -> dict:
    selected=defaultdict(dict)
    by_year=defaultdict(list)
    for r in all_rows:
        by_year[r.day.year].append(r)
        if r.code in SELECTED:
            if r.day in selected[r.code]:
                raise ValueError("duplicate multi-year key")
            selected[r.code][r.day]=r
    if set(selected)!=set(SELECTED):
        raise ValueError("missing selected code")
    result={}
    for y in YEARS:
        source=by_year[y]
        counts=Counter(r.code for r in source if any(r.errors))
        support={}
        profiles={}
        for code in SELECTED:
            panel=selected[code]
            rs=[panel[d] for d in sorted(panel) if d.year==y]
            valid={r.day for r in rs if not any(r.errors)}
            units=sorted({r.units for r in rs})
            ids={r.identity for r in rs}
            names=sorted({r.name for r in rs})
            comparable=valid if len(units)==len(ids)==1 else set()
            weekly={}
            reasons=Counter()
            for d in axis(y):
                kind,record=completed_week(panel,d)
                reasons[kind]+=1
                if record is not None:
                    weekly[d]=record
            support[code]=weekly
            profiles[code]={"observed":len(rs),"reconciled":len(valid),
                "unobserved_source_labels":len(axis(y))-len(rs),"distinct_unit_labels":len(units),
                "provider_unit_labels":units,"distinct_identity_triplets":len(ids),
                "provider_name_labels":names,"observed_first":rs[0].day.isoformat() if rs else None,
                "observed_last":rs[-1].day.isoformat() if rs else None,
                "stable_identity_year_reconciled_labels":len(comparable),
                "completed_week_coverage":dict(reasons),"per_code_error":errors(list(weekly.values()))}
        core_common=set.intersection(*(set(support[c]) for c in CORE))
        all_common=set.intersection(*(set(support[c]) for c in SELECTED))
        for code in SELECTED:
            profiles[code]["all_four_same_target_label_error"]=errors([support[code][d] for d in sorted(all_common)])
            if code in CORE:
                profiles[code]["core_three_same_target_label_error"]=errors([support[code][d] for d in sorted(core_common)])
        core_obs=set.intersection(*({d for d,r in selected[c].items() if d.year==y and not any(r.errors)} for c in CORE))
        all_obs=set.intersection(*({d for d,r in selected[c].items() if d.year==y and not any(r.errors)} for c in SELECTED))
        result[str(y)]={"source_rows":len(source),"contract_codes":len({r.code for r in source}),
             "report_labels":len(axis(y)),"identity_quarantine_rows":sum(counts.values()),
             "identity_quarantine_by_code":dict(counts),
             "core_three_common_reconciled_observation_labels":len(core_obs),
             "all_four_common_reconciled_observation_labels":len(all_obs),
             "core_three_common_weekly_targets":len(core_common),"all_four_common_weekly_targets":len(all_common),
             "selected":profiles}
    # Across-year observed metadata transitions; no inference of actual listing date.
    transitions={}
    for code,panel in sorted(selected.items()):
        rs=[panel[d] for d in sorted(panel)]
        transitions[code]={"first_observed_label":rs[0].day.isoformat(),
            "name_label_transitions":sum(a.name!=b.name for a,b in zip(rs[:-1],rs[1:],strict=True)),
            "unit_label_transitions":sum(a.units!=b.units for a,b in zip(rs[:-1],rs[1:],strict=True)),
            "identity_triplet_transitions":sum(a.identity!=b.identity for a,b in zip(rs[:-1],rs[1:],strict=True))}
    return {"annual":result,"observed_metadata_transitions":transitions}


def receipt_bytes(root: Path) -> bytes:
    root=Path(root)
    capture=json.loads(base.pinned(root/RECEIPT,RECEIPT_SHA,8192))
    old=json.loads(base.pinned(root/base.RECEIPT,base.RECEIPT_SHA,4096))
    if old!=[s.capture_entry for s in base.SPECS] or len(capture)!=5:
        raise ValueError("source receipt mismatch")
    provenance={}
    rows=[]
    for y in YEARS:
        s=spec(y)
        entry=capture[y-2019] if y<2024 else old[1]
        if (entry["sha256"]!=s.sha or entry["bytes"]!=s.archive_bytes or entry["status"]!=200
                or entry["source"]!="https://www.cftc.gov/files/dea/history/"+s.file
                or (y<2024 and entry["year"]!=y)):
            raise ValueError("receipt archive identity mismatch")
        rows.extend(parse_year(base.pinned(root/s.file,s.sha,4_000_000),y))
        provenance[str(y)]={**entry,"payload_sha256":s.payload_sha,"header_sha256":s.header_sha}
    result={"schema":"quantai-cftc-tff-panel-2019-2024-v1",
        "status":"latest-capture local historical research, retrospective OI baseline only",
        "sources":{"official_index":base.INDEX,"terms":base.TERMS,"release_schedule":base.SCHEDULE,
                   "schedule_change":base.SCHEDULE_CHANGE,"new_receipt_sha256":RECEIPT_SHA,
                   "prior_2024_receipt_sha256":base.RECEIPT_SHA,"archives":provenance,
                   "rights":"conditional-review; no redistribution or commercial clearance"},
        "protocol":{"years":list(YEARS),"fixed_contract_codes":list(SELECTED),
            "observed_non_tuesday_labels":["2020-12-21","2023-07-03"],
            "date_note":"exact provider report labels; missing/holiday-shifted weeks not invented or bridged",
            "metadata":"first observed report label not proven listing date; unit/name changes not conversion or economic equivalence",
            "target":"percent OI contract-count change from exact report date d-7 to d; not price, return or trade",
            "issue":"d 00:00 UTC; latest-capture historical proxy only",
            "lag_proxy_days":list(LAGS),"availability":"report date + L calendar days 00:00 UTC strictly before issue; not actual publication",
            "predictions":"zero percent change vs most recent available exact weekly percent change, no training or lag selection",
            "chain":"exact consecutive d,d-7,d-14,d-21,d-28 labels, same contract/identity/units, reconciled endpoints",
            "support":"identical per-code dates across all three lags; separately same dates across three core/all four contracts; never pool raw contracts or errors",
            "scale_ticks_per_percent":SCALE,"metric":"MAE, paired total absolute error delta vs zero; rounds ties-even; fewer than 20 labels suppressed",
            "actual_historical_availability_verified":False,"all_capture_times_after_all_historical_issues":True},
        "results":study(rows),
        "claims":{"model_performance_verified":False,"forecast_edge":False,"price_return_predicted":False,
                  "actual_live_data":False,"as_issued_verified":False,"trading_signal":False,
                  "orders_authorized":False,"commercial_clearance":False,"raw_rows_exported":False},
        "limitations":["historical revisions possible; latest capture cannot prove as-issued data",
            "2024 original receipt logs request start only, all years capture in 2026",
            "December 2026 semiweekly release change not back-applied",
            "fixed baseline retrospective not genuine prospective test or independently registered study",
            "contract counts are neither price returns nor comparable cross-contract notional",
            "no selection by result, no trade or model significance claims"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
