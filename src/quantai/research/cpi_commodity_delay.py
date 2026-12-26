"""BLS CPI adjustment and WB commodity release-proxy sensitivity, descriptive only."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.data import bls_macro_source as bls
from quantai.data import worldbank_commodity as wb
from quantai.research import commodity_breadth_context as breadth

DAYS=(5,10)
DELAYS=wb.DELAYS
PRIMARY=(10,3)
WINDOWS=((date(2018,1,1),date(2019,12,1)),(date(2020,1,1),date(2022,12,1)),
         (date(2023,1,1),date(2024,12,1)),(date(2025,1,1),date(2026,11,1)))
TARGETS={"NSA":bls.IDS[0],"SA":bls.IDS[1]}
MIN_N=12


def source_month(m:date,issue_day:int,delay:int)->date|None:
    if m.day!=1 or type(issue_day) is not int or issue_day not in DAYS or type(delay) is not int or delay not in DELAYS:
        raise ValueError("fixed issue grid")
    issue=datetime(m.year,m.month,issue_day,tzinfo=UTC)
    # Availability choice purely clock-driven; no searching older valid price if missing.
    for age in (1,2):
        candidate=bls.shift(m,-age)
        t=wb.available_at(wb.Observation(candidate,Decimal(1),wb.CAPTURE),"release_proxy",delay)
        if t<issue:
            return candidate
    return None


def cpi_change(panel:dict,m:date)->dict|None:
    out={}
    prev=bls.shift(m,-1)
    for k,sid in TARGETS.items():
        a,b=(panel[sid].get(d) for d in (prev,m))
        if a is None or b is None or a.value is None or b.value is None or a.value<=0 or b.value<=0:
            return None
        out[k]=round(10_000*(Fraction(b.value,a.value)-1))
    return out


def candidate(panel:dict,m:date,issue_day:int,delay:int)->tuple[dict|None,str]:
    f=source_month(m,issue_day,delay)
    if f is None:
        return None,"proxy_clock_unavailable"
    p=bls.shift(f,-12)
    v,s=breadth.changes(panel,f)
    old,os=breadth.changes(panel,p)
    if v is None:
        return None,"current_commodity_break_or_missing"
    if old is None:
        return None,"placebo_commodity_break_or_missing"
    if any(x!="admitted" for x in (*s.values(),*os.values())):
        raise ValueError("inconsistent pair status")
    return {"age":(m.year-f.year)*12+m.month-f.month,
            "current":breadth.row_metrics(v)["group_median"],
            "older_12m":breadth.row_metrics(old)["group_median"]},"admitted"


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def association(pairs:list[tuple[int,int]])->dict:
    n=len(pairs)
    if not n:
        return {"n":0,"signed_r_squared":None,"sign_agreement":0}
    sx=sum(x for x,_ in pairs)
    sy=sum(y for _,y in pairs)
    vx=n*sum(x*x for x,_ in pairs)-sx*sx
    vy=n*sum(y*y for _,y in pairs)-sy*sy
    cov=n*sum(x*y for x,y in pairs)-sx*sy
    sign=(cov>0)-(cov<0)
    score=rat(Fraction(sign*cov*cov,vx*vy)) if n>=MIN_N and vx>0 and vy>0 else None
    agreement=sum(breadth.sign(x)==breadth.sign(y) for x,y in pairs)
    return {"n":n,"signed_r_squared":score,"sign_agreement":agreement,
            "sign_agreement_fraction":rat(Fraction(agreement,n)),
            "positive_negative_opposite":sum(x*y<0 for x,y in pairs),
            "zero_in_either":sum(x==0 or y==0 for x,y in pairs)}


def table(rows:list[tuple[dict,dict]])->dict:
    return {c:{g:{mode:association([(x[mode][g],y[c]) for y,x in rows]) for mode in ("current","older_12m")}
               for g in breadth.GROUPS} for c in TARGETS}


def age_key(d:int,lag:int)->str:
    return f"day{d}_delay{lag}"


def block_ranges(rows:dict)->dict:
    years=sorted({m.year for m in rows})
    values={(c,g,mode):[] for c in TARGETS for g in breadth.GROUPS for mode in ("current","older_12m")}
    blocks=[]
    for y in years:
        kept=[x for m,x in rows.items() if m.year!=y]
        a=table(kept)
        blocks.append({"omitted_calendar_year":y,"remaining_n":len(kept)})
        for key in values:
            c,g,mode=key
            score=a[c][g][mode]["signed_r_squared"]
            if score is not None:
                values[key].append(Fraction(*score))
    return {"blocks":blocks,"ranges_not_confidence_intervals":{"|".join(k):{"min":rat(min(v)),"max":rat(max(v)),
            "positive_ranges":sum(x>0 for x in v),"nonpositive_ranges":sum(x<=0 for x in v),"supported_blocks":len(v)}
            if v else None for k,v in values.items()}}


def window(bls_panel:dict,wb_panel:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    months=bls.months(start,end)
    modes=[(d,lag) for d in DAYS for lag in DELAYS]
    status=Counter()
    own={age_key(*k):{} for k in modes}
    for m in months:
        y=cpi_change(bls_panel,m)
        if y is None:
            status["CPI_exact_adjacent_missing"]+=1
            continue
        for d,lag in modes:
            key=age_key(d,lag)
            x,s=candidate(wb_panel,m,d,lag)
            status[f"{key}|{s}"]+=1
            if x is not None:
                own[key][m]=(y,x)
    common=sorted(set.intersection(*(set(r) for r in own.values())))
    compared={k:{m:p[m] for m in common} for k,p in own.items()}
    primary=compared[age_key(*PRIMARY)]
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(months),
            "status":dict(status),"all_mode_common":len(common),"per_mode_own_support":{k:len(v) for k,v in own.items()},
            "CPI_SA_NSA_sign_disagreement_common":sum(breadth.sign(y["SA"])!=breadth.sign(y["NSA"]) for y,_ in primary.values()),
            "proxy_source_age_counts":{k:dict(Counter(str(x["age"]) for _,x in v.values())) for k,v in compared.items()},
            "source_age_changes_vs_primary":{k:sum(v[m][1]["age"]!=primary[m][1]["age"] for m in common) for k,v in compared.items()},
            "fixed_associations":{k:table(list(v.values())) for k,v in compared.items()},
            "primary_calendar_year_delete":block_ranges(primary),"historical_as_issued_eligible":0}


def receipt_bytes(bls_root:Path,wb_root:Path)->bytes:
    b,_=bls.load_bls(bls_root)
    w=wb.load_pilot(wb_root)
    result={"schema":"quantai-cpi-commodity-delay-v1","classification":"actual revised-source descriptive CPI/commodity release-proxy sensitivity, not forecast",
            "pins":{"BLS_receipt":bls.RECEIPT_SHA,"BLS_payload":bls.SOURCE_SHA,"WB_receipt":wb.RECEIPT_SHA256,"WB_payload":wb.SOURCE_SHA256,
                    "rights":"BLS generally government-created public domain with exceptions; World Bank CC BY4 and additional source-specific rights; local research only"},
            "method":{"CPI":"US CPI-U SA and NSA exact adjacent monthly ratio changes rounded bp, no annual CPI or country generalization; missing Oct2025 prevents Oct/Nov changes",
                      "commodity":"fixed three-by-three Pink Sheet category medians of adjacent reference price changes rounded bp, reject missing/nonpositive or documented convention break",
                      "issue":"fixed day5/day10 UTC and native WB second weekday proxy + next midnight + delays0/3/7, strict prior cutoff; choose calendar age1 or2 by clock only, never data-driven fallback",
                      "placebo":"same category change 12 months before chosen source month, season-preserving older label, not actual causal placebo or predictive baseline",
                      "comparison":"exact aligned common target months across six clock scenarios and all three category/current+older pairs; signed Pearson r-squared and sign agreement, min12 pairs for association",
                      "blocks":"primary day10 delay3 calendar-year delete-one range of signed squared correlations, no p-values/CI or independence",
                      "vintage":"current BLS and WB revised snapshots captured December2026; early clocks retrospective proxies only and target CPI realized later; no as-issued evidence or forecast",
                      "windows":"fixed 2018-19,2020-22,2023-24,2025-Nov26; not pristine holdout and no tuning"},
            "windows":[window(b,w.rows,a,z) for a,z in WINDOWS],
            "claims":{"historical_as_issued":False,"forecast":False,"causality":False,"statistical_significance":False,
                      "actual_orders":False,"investment_signal":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
