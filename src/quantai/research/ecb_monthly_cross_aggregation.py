"""Exact monthly ECB cross-quote aggregation falsification; not FX returns."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import UTC, date, datetime
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from quantai.data import ecb_reference_fx as ecb
from quantai.paper.journal import _checked_local_path

PAIRS=("JPY","GBP","CHF","SGD","RUB")
MIN_DAYS=15
WINDOWS=((date(1999,1,1),date(2009,12,1)),(date(2010,1,1),date(2019,12,1)),(date(2020,1,1),date(2026,11,1)))


def shift(m:date)->date:
    if m.day!=1:
        raise ValueError("month start")
    return date(m.year+(m.month==12),m.month%12+1,1)


def mean(xs:list[Fraction])->Fraction:
    if not xs or any(type(x) is not Fraction or x<=0 for x in xs):
        raise ValueError("positive exact quote list")
    return sum(xs,Fraction())/len(xs)


def sign(x:Fraction)->int:
    return (x>0)-(x<0)


def month_stats(rows:tuple[ecb.ReferenceRow,...],currency:str,month:date)->dict:
    if currency not in PAIRS or not rows:
        raise ValueError("registered pair and nonempty month")
    if any(r.day.replace(day=1)!=month or r.rates.get("EUR")!=Fraction(1) for r in rows):
        raise ValueError("month or EUR identity")
    if any(a.day>=b.day for a,b in pairwise(rows)):
        raise ValueError("strict native chronology")
    a=[r.rates["USD"] for r in rows if r.rates.get("USD") is not None]
    b=[r.rates[currency] for r in rows if r.rates.get(currency) is not None]
    paired=[(r.rates["USD"],r.rates[currency]) for r in rows if r.rates.get("USD") is not None and r.rates.get(currency) is not None]
    out={"native":len(rows),"usd":len(a),"quote":len(b),"common":len(paired)}
    if len(paired)<MIN_DAYS or len(paired)!=len(rows):
        return out
    direct=mean([y/x for x,y in paired])
    reverse=mean([x/y for x,y in paired])
    ratio=mean([y for _,y in paired])/mean([x for x,_ in paired])
    if direct*reverse<1:
        raise ValueError("reciprocal mean inequality")
    out["admitted"]=(direct,ratio,reverse,1/direct)
    return out


def available(rows:tuple[ecb.ReferenceRow,...],month:date,history:ecb.Archive,lag:int)->bool:
    if not rows or lag not in (1,2,7):
        raise ValueError("native rows and registered lag")
    nxt=shift(month)
    issue=datetime(nxt.year,nxt.month,5,tzinfo=UTC)
    return all(ecb.available_at(r,history.capture,"retrospective_emulation",lag)<=issue for r in rows)


def groups(history:ecb.Archive)->dict:
    out={}
    previous=None
    for r in history.rows:
        if previous is not None and r.day<=previous or r.day>history.capture.date():
            raise ValueError("history chronology")
        previous=r.day
        m=r.day.replace(day=1)
        if shift(m)<=history.capture.date():
            out.setdefault(m,[]).append(r)
    return {m:tuple(xs) for m,xs in out.items()}


def ppm(x:Fraction)->int:
    return round(x*1_000_000)


def window(by_month:dict,history:ecb.Archive,currency:str,start:date,end:date)->dict:
    if start.day!=1 or end.day!=1 or start>end:
        raise ValueError("valid month interval")
    states=Counter({k:0 for k in ("observed_months","native_rows","missing_usd_rows","missing_quote_rows","missing_common_rows","month_not_full_common_support","strict_full_support_months","ratio_of_means_equal_direct_mean","reciprocal_mean_equal_inverse_mean")})
    support=Counter()
    valid={}
    errors=[]
    reciprocal=[]
    for m in sorted(x for x in by_month if start<=x<=end):
        rows=by_month[m]
        r=month_stats(rows,currency,m)
        states["observed_months"]+=1
        states["native_rows"]+=r["native"]
        states["missing_usd_rows"]+=r["native"]-r["usd"]
        states["missing_quote_rows"]+=r["native"]-r["quote"]
        states["missing_common_rows"]+=r["native"]-r["common"]
        states["month_not_full_common_support"]+=r["native"]!=r["common"]
        if "admitted" not in r:
            continue
        states["strict_full_support_months"]+=1
        a,b,c,d=r["admitted"]
        states["ratio_of_means_equal_direct_mean"]+=a==b
        states["reciprocal_mean_equal_inverse_mean"]+=c==d
        errors.append(ppm(abs(b/a-1)))
        reciprocal.append(ppm(c/d-1))
        flags={lag:available(rows,m,history,lag) for lag in (1,2,7)}
        for lag,flag in flags.items():
            support[str(lag)]+=flag
        valid[m]=(a,b,c,d,flags)
    directions=Counter()
    for a,b in pairwise(sorted(valid)):
        if shift(a)!=b:
            directions["nonadjacent_skipped"]+=1
            continue
        p,q=valid[a],valid[b]
        directions["adjacent_full_support"]+=1
        directions["ratio_vs_direct_sign_diff"]+=sign(q[1]-p[1])!=sign(q[0]-p[0])
        directions["reverse_mean_vs_inverse_mean_sign_diff"]+=sign(q[2]-p[2])!=sign(q[3]-p[3])
        directions["lag2_previous_month_available_at_day5"]+=p[4][2]
        directions["lag7_previous_month_available_at_day5"]+=p[4][7]
    # Aggregate magnitudes only: rounded parts per million, not raw prices.
    expected=(end.year-start.year)*12+end.month-start.month+1
    return {"start":start.isoformat(),"end":end.isoformat(),"expected_calendar_months":expected,
            "absent_source_months":expected-states["observed_months"],"coverage":dict(states),
            "proxy_month_available_at_next_month_day5":{str(k):support[str(k)] for k in (1,2,7)},
            "ratio_abs_discrepancy_ppm_max":max(errors,default=None),
            "reciprocal_gap_ppm_max":max(reciprocal,default=None),
            "directions":{k:directions[k] for k in ("adjacent_full_support","nonadjacent_skipped","ratio_vs_direct_sign_diff","reverse_mean_vs_inverse_mean_sign_diff","lag2_previous_month_available_at_day5","lag7_previous_month_available_at_day5")},
            "actual_historical_as_issued_months":0}


def receipt_bytes(root:Path)->bytes:
    for filename in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(root/filename,exists=True)
    history=ecb.load_archive(root/"eurofxref-hist.zip",root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    by_month=groups(history)
    result={"schema":"quantai-ecb-monthly-cross-aggregation-v1",
            "classification":"actual retrospective reference quote aggregation falsification; private research-only",
            "source":{"archive_sha256":history.zip_digest,"receipt_sha256":history.receipt_digest,"csv_sha256":history.csv_digest,
                      "reference":ecb.ECB_REFERENCE,"terms":ecb.ECB_TERMS,"capture":history.capture.isoformat()},
            "method":{"quote":"currency units per USD, derived from EUR reference legs; averages are not returns",
                      "support":"all native labels in completed calendar month must have both currencies and >=15 matched dates; no calendars/holidays inferred",
                      "order":"equal-day arithmetic mean of daily cross vs ratio of means of source legs; mean of daily reciprocal vs reciprocal of mean; exact fractions",
                      "direction":"adjacent months only within fixed windows, strict exact sign change of level, no trading or return interpretation",
                      "availability":"all native effective labels proxy-available by next month day5 UTC at lag1/2/7 calendar days; no historical as-issued verification",
                      "privacy":"local aggregate only; ppm magnitude rounded ties-to-even; no raw quote rows"},
            "source_rows":len(history.rows),"complete_source_months":len(by_month),
            "pairs":{k:[window(by_month,history,k,a,b) for a,b in WINDOWS] for k in PAIRS},
            "claims":{"forecast":False,"as_issued":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
