"""Calendar endpoint falsification for four official market-reference families."""
from __future__ import annotations

import hashlib
import json
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path
from quantai.research import fed_h10_broad_reference as h10
from quantai.research import nyfed_funding_reference as ny
from quantai.research import treasury_current_coverage as treasury

FAMILIES=("H10","ECB_USD_per_EUR","Treasury_10y_minus_2y","SOFR_minus_OBFR")
AGES=(1,3,5)
MAX_SPAN=5
WINDOWS=((date(2019,1,1),date(2021,12,31)),(date(2022,1,1),date(2024,12,31)),
         (date(2025,1,1),date(2026,12,18)))


def sign(v:Fraction)->str:
    return "positive" if v>0 else "negative" if v<0 else "zero"


def panels(index:dict,fx:dict,nominal:dict,funding:dict)->tuple[dict,tuple[date,...]]:
    out={k:{} for k in FAMILIES}
    out["H10"]={d:Fraction(v) for d,v in index.items() if v is not None}
    out["ECB_USD_per_EUR"]={d:r.rates["USD"] for d,r in fx.items() if r.rates.get("USD") is not None}
    for d,v in nominal.items():
        a,b=v.get("10 Yr"),v.get("2 Yr")
        if a is not None and b is not None:
            out["Treasury_10y_minus_2y"][d]=Fraction(a-b)*100
    a,b=(funding[k] for k in ("SOFR","OBFR"))
    for d in set(a)&set(b):
        p,q=a[d],b[d]
        if all(x.footnote is None and not x.revision and x.percentiles is not None for x in (p,q)):
            out["SOFR_minus_OBFR"][d]=Fraction(p.bp-q.bp)
    union=tuple(sorted(set(index)|set(fx)|set(nominal)|set(a)|set(b)))
    return out,union


def latest(labels:tuple[date,...],target:date,max_age:int,*,strict:bool=False)->date|None:
    if max_age not in AGES or type(max_age) is not int:
        raise ValueError("fixed age")
    i=(bisect_left(labels,target) if strict else bisect_right(labels,target))-1
    if i<0:
        return None
    d=labels[i]
    return d if (target-d).days<=max_age else None


def carry(target:date,axes:dict,max_age:int)->dict:
    return {k:latest(axes[k],target,max_age) for k in FAMILIES}


def carry_audit(axis:tuple[date,...],values:dict,max_age:int)->dict:
    if max_age not in AGES:
        raise ValueError("fixed age")
    axes={k:tuple(sorted(values[k])) for k in FAMILIES}
    states=Counter()
    stale_by_family=Counter()
    carry_zero=Counter()
    observed_zero=Counter()
    same_target_covered=0
    prev_pair_supported=0
    for d in axis:
        labels=carry(d,axes,max_age)
        present=all(x is not None for x in labels.values())
        exact=all(x==d for x in labels.values())
        states["targets"]+=1
        states["naive_all_fields_present"]+=present
        states["strict_all_date_equal"]+=exact
        if not present:
            states["naive_incomplete"]+=1
            continue
        same_target_covered+=1
        stale=sum(x!=d for x in labels.values())
        states[f"naive_complete_with_{stale}_stale_fields"]+=1
        for k,x in labels.items():
            stale_by_family[k]+=x!=d
        prev=d-timedelta(days=1)
        # Prior calendar day comparison stays inside study window.
        if prev<axis[0]:
            continue
        prior=carry(prev,axes,max_age)
        if not all(x is not None for x in prior.values()):
            continue
        prev_pair_supported+=1
        for k in FAMILIES:
            a,b=prior[k],labels[k]
            if a==b:
                carry_zero[k]+=1
            elif values[k][a]==values[k][b]:
                observed_zero[k]+=1
    if same_target_covered!=states["naive_all_fields_present"]:
        raise ValueError("coverage accounting")
    return {"max_age_calendar_days":max_age,"counts":{k:states[k] for k in ("targets","naive_all_fields_present","strict_all_date_equal","naive_incomplete",*(f"naive_complete_with_{i}_stale_fields" for i in range(5)))},
            "false_fresh_complete":states["naive_all_fields_present"]-states["strict_all_date_equal"],
            "stale_fields_in_naive_complete":{k:stale_by_family[k] for k in FAMILIES},
            "both_calendar_day_panels_naively_complete":prev_pair_supported,
            "synthetic_zero_same_carried_endpoint":{k:carry_zero[k] for k in FAMILIES},
            "equal_values_distinct_native_endpoints":{k:observed_zero[k] for k in FAMILIES}}


def pair_audit(axis:tuple[date,...],values:dict)->dict:
    axes={k:tuple(sorted(values[k])) for k in FAMILIES}
    common=sorted(set.intersection(*(set(v) for v in values.values()))&set(axis))
    union_prev=dict(zip(axis[1:],axis[:-1],strict=True))
    totals=Counter()
    mismatches=Counter()
    direction_flips=Counter()
    sign_matrix={k:Counter() for k in FAMILIES}
    spans=Counter()
    for p,d in zip(common,common[1:],strict=False):
        span=(d-p).days
        if span>MAX_SPAN:
            totals["joint_pair_span_excluded"]+=1
            continue
        own={k:latest(axes[k],d,MAX_SPAN,strict=True) for k in FAMILIES}
        if any(x is None or x<p for x in own.values()):
            raise ValueError("joint previous date must be available to every family")
        totals["exact_current_joint_pair"]+=1
        totals["joint_previous_is_adjacent_native_union"]+=union_prev.get(d)==p
        totals["any_own_previous_endpoint_differs"]+=any(x!=p for x in own.values())
        spans[str(span)]+=1
        changed=False
        for k,x in own.items():
            own_s=sign(values[k][d]-values[k][x])
            joint_s=sign(values[k][d]-values[k][p])
            mismatches[k]+=x!=p
            direction_flips[k]+=own_s!=joint_s
            changed|=own_s!=joint_s
            sign_matrix[k][f"{own_s}|{joint_s}"]+=1
        totals["any_direction_flip"]+=changed
    return {"exact_current_labels":len(common),"counts":{k:totals[k] for k in ("joint_pair_span_excluded","exact_current_joint_pair","joint_previous_is_adjacent_native_union","any_own_previous_endpoint_differs","any_direction_flip")},"joint_span_calendar_days":dict(spans),
            "own_previous_endpoint_differs_by_family":{k:mismatches[k] for k in FAMILIES},
            "direction_flip_by_family":{k:direction_flips[k] for k in FAMILIES},
            "own_vs_joint_direction_matrix":{k:{f"{a}|{b}":v[f"{a}|{b}"] for a in ("negative","zero","positive") for b in ("negative","zero","positive")} for k,v in sign_matrix.items()}}


def window(data:dict,union:tuple[date,...],start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    axis=tuple(d for d in union if start<=d<=end)
    if not axis:
        raise ValueError("empty native window")
    values={k:{d:v for d,v in p.items() if start<=d<=end} for k,p in data.items()}
    if set(values)!=set(FAMILIES):
        raise ValueError("four source families")
    return {"start":start.isoformat(),"end":end.isoformat(),"native_union_targets":len(axis),
            "native_valid_family_counts":{k:len(v) for k,v in values.items()},
            "carry_sensitivity":[carry_audit(axis,values,a) for a in AGES],"pair_alignment":pair_audit(axis,values),
            "historical_as_issued_eligible":0}


def receipt_bytes(h10_root:Path,ecb_root:Path,old_root:Path,current_root:Path,nyfed_root:Path)->bytes:
    index,_=h10.load(h10_root)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    fx=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    nominal,_,_=treasury.combine(old,values)
    f,_=ny.load(nyfed_root)
    data,union=panels(index,{r.day:r for r in fx.rows},nominal,f)
    result={"schema":"quantai-cross-session-alignment-v1","classification":"actual retrospective source-date calendar falsification, not co-trading or market signal",
            "pins":{"H10":h10.RECEIPT_SHA,"ECB":fx.receipt_digest,"Treasury_archive":tsy.RECEIPT_SHA256,
                    "Treasury_current":treasury.RECEIPT_SHA,"NYFed":ny.RECEIPT_SHA,"NYFed_notice":ny.NOTICE,"NYFed_terms":ny.TERMS,
                    "rights":"local research conditional source terms; no raw redistribution or commercial clearance"},
            "method":{"families":"H10 nominal broad index ticks, ECB USD per EUR, Treasury 10y-2y annual bp, clean SOFR-OBFR annual bp, not pooled/returns",
                      "target_axis":"union of native date labels including explicit nonnumeric, actual closures unknown; fixed within-window bounds, no assumed session calendar",
                      "carry_control":"hypothetical latest valid observation label <=target within max1/3/5 calendar days; not first-available; falsely fresh if all fields present but one+ source dates differ; no real forward fill",
                      "zero_moves":"on target and previous calendar day with all carry fields present, same source endpoint creates synthetic zero; distinct endpoints equal numeric value separately",
                      "pair_control":"same exact current common date, compare each family preceding own date to preceding joint common date within 5 days; fixed direction changes only; strict native union adjacency count distinct",
                      "limitations":"even shared observation labels not simultaneous close/publication, variable interval duration, source revisions, no realized executable return or historical availability proof"},
            "windows":[window(data,union,a,b) for a,b in WINDOWS],
            "claims":{"historical_as_issued":False,"synchronous_close":False,"forecast":False,"causality":False,
                      "investment_signal":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
