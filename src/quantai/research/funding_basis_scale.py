"""NY Fed funding-basis location/scale sensitivity on strict prior native labels."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.research import nyfed_funding_reference as ny

N=40
LAGS=(2,5)
PRIMARY=2
FLOORS=(0,1,2)
FIXED=5
MIN_BLOCK=100
WINDOWS=((date(2019,1,1),date(2021,12,31)),(date(2022,1,1),date(2024,12,31)),
         (date(2025,1,1),date(2026,12,23)))


def native(panels:dict)->tuple[tuple[date,...],dict,dict]:
    if set(panels)!={"SOFR","OBFR"}:
        raise ValueError("two native reference series")
    a,b=(panels[k] for k in ("SOFR","OBFR"))
    axis=tuple(sorted(set(a)|set(b)))
    clean={}
    status={}
    for d in axis:
        p,q=a.get(d),b.get(d)
        if p is None or q is None:
            status[d]="unmatched_native_label"
        elif p.day!=d or q.day!=d:
            raise ValueError("native date identity")
        elif any(x.footnote is not None or x.revision or x.percentiles is None for x in (p,q)):
            status[d]="flagged_or_missing_percentile"
        else:
            if any(type(x.bp) is not int for x in (p,q)):
                raise ValueError("annual bp precision")
            clean[d]=(p.bp,q.bp,p.bp-q.bp)
            status[d]="admitted"
    return axis,clean,status


def location_scale(values:list[int])->tuple[Fraction,Fraction]:
    if len(values)!=N or any(type(x) is not int for x in values):
        raise ValueError("fixed prior integer rates")
    vals=[Fraction(v) for v in values]
    loc=median(vals)
    mad=median([abs(v-loc) for v in vals])
    return loc,mad


def observation(axis:tuple[date,...],clean:dict,i:int,lag:int)->dict|None:
    if not 0<=i<len(axis) or type(lag) is not int or lag not in LAGS:
        raise ValueError("fixed index/lag")
    stop=i-lag+1
    start=stop-N
    if start<0 or axis[i] not in clean:
        return None
    labels=axis[start:stop]
    if len(labels)!=N or any(d not in clean for d in labels):
        return None
    rates=[clean[d] for d in labels]
    current=clean[axis[i]]
    stats=[location_scale([v[k] for v in rates]) for k in range(3)]
    dev=[abs(Fraction(v)-p[0]) for v,p in zip(current,stats,strict=True)]
    spread_mad=stats[2][1]
    flags={f"mad_floor{floor}":dev[2]>3*max(spread_mad,Fraction(floor)) for floor in FLOORS}
    flags["fixed_5bp"]=dev[2]>FIXED
    component=tuple(dev[k]>3*max(stats[k][1],Fraction(1)) for k in (0,1))
    return {"median":stats[2][0],"mad":spread_mad,"deviation":dev[2],"flags":flags,
            "component_flags":component,"mad_floor1_threshold":3*max(spread_mad,Fraction(1))}


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def stats(items:list[dict])->dict:
    n=len(items)
    if not n:
        return {"n":0,"flags":None}
    flags=("fixed_5bp",*(f"mad_floor{k}" for k in FLOORS))
    base="mad_floor1"
    partition=Counter()
    for r in items:
        basis=r["flags"][base]
        s,o=r["component_flags"]
        partition[f"{int(basis)}{int(s)}{int(o)}"]+=1
    return {"n":n,"median_prior_MAD_bp":rat(median([x["mad"] for x in items])),
            "prior_MAD_zero_count":sum(x["mad"]==0 for x in items),
            "prior_MAD_below_1bp":sum(x["mad"]<1 for x in items),
            "prior_MAD_below_2bp":sum(x["mad"]<2 for x in items),
            "median_current_abs_deviation_bp":rat(median([x["deviation"] for x in items])),
            "mean_adaptive_primary_threshold_bp":rat(sum(x["mad_floor1_threshold"] for x in items)/n),
            "flags":{k:{"count":sum(x["flags"][k] for x in items),
                        "disagreement_vs_floor1":sum(x["flags"][k]!=x["flags"][base] for x in items),
                        "on_vs_floor1_off":sum(x["flags"][k] and not x["flags"][base] for x in items),
                        "off_vs_floor1_on":sum(not x["flags"][k] and x["flags"][base] for x in items)}
                     for k in flags},
            "basis_sofr_obfr_primary_flag_partition":{f"{a}{b}{c}":partition[f"{a}{b}{c}"] for a in (0,1) for b in (0,1) for c in (0,1)}}


def year_delete(rows:dict)->dict:
    vals=[]
    blocks=[]
    for year in sorted({m.year for m in rows}):
        kept=[r for m,r in rows.items() if m.year!=year]
        ok=len(kept)>=MIN_BLOCK
        blocks.append({"omitted_year":year,"remaining_n":len(kept),"descriptive_support":ok})
        if ok:
            diff=sum(r["flags"]["mad_floor1"]-r["flags"]["fixed_5bp"] for r in kept)
            vals.append(Fraction(diff,len(kept)))
    return {"blocks":blocks,"primary_minus_fixed_flag_fraction_range_not_CI":
            {"min":rat(min(vals)),"max":rat(max(vals)),"positive":sum(v>0 for v in vals),
             "nonpositive":sum(v<=0 for v in vals)} if vals else None}


def window(axis:tuple[date,...],clean:dict,status:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    target=[(i,d) for i,d in enumerate(axis) if start<=d<=end]
    own={lag:{d:r for i,d in target if (r:=observation(axis,clean,i,lag)) is not None} for lag in LAGS}
    common=sorted(set.intersection(*(set(r) for r in own.values())))
    paired={lag:{d:r[d] for d in common} for lag,r in own.items()}
    result={"start":start.isoformat(),"end":end.isoformat(),"native_union_labels":len(target),
            "native_status":dict(Counter(status[d] for _,d in target)),
            "own_support":{str(k):len(r) for k,r in own.items()},"lag_common":len(common),
            "lag_primary_floor1_disagreement":sum(paired[2][d]["flags"]["mad_floor1"]!=paired[5][d]["flags"]["mad_floor1"] for d in common),
            "lag_primary_fixed_disagreement":sum(paired[2][d]["flags"]["fixed_5bp"]!=paired[5][d]["flags"]["fixed_5bp"] for d in common),
            "comparisons":{str(k):stats(list(r.values())) for k,r in paired.items()},
            "primary_year_delete":year_delete(paired[PRIMARY]),"historical_as_issued_eligible":0}
    return result


def receipt_bytes(root:Path)->bytes:
    panels,_=ny.load(root)
    axis,clean,status=native(panels)
    result={"schema":"quantai-funding-basis-scale-v1","classification":"actual retrospective funding-reference scale diagnostic, not forecast or market stress alert",
            "pins":{"nyfed_receipt":ny.RECEIPT_SHA,"payload":{k:v[1] for k,v in ny.PINS.items()},
                    "notice":ny.NOTICE,"terms":ny.TERMS,"rights":"private local research; NY Fed reference rates and upstream rights retained, no commercial clearance"},
            "method":{"basis":"SOFR minus OBFR annual percentage rates in integer bp; secured vs unsecured overnight reference, not tradable price/return or causal liquidity stress",
                      "axis":"native union of effective date labels, no implied official holiday calendar; require matching rates with no revision/footnotes/missing percentiles; never compress known missing union labels",
                      "prior":"40 consecutive observed union labels ending lag2 or lag5 before target, same clean support, no target or intervening labels in fit",
                      "scale":"exact preceding median and MAD, current absolute deviation; fixed >5bp vs >3 times max(MAD, floor0/1/2bp), floor1 primary; strict inequality, ties not flags",
                      "components":"separate SOFR and OBFR prior median/MAD, component floor1 flags, exact 2x2x2 basis/component joint counts; not causal or risk event labels",
                      "support":"same target support across lags and all scale rules, fixed 2019-21/2022-24/2025-Dec23 2026 windows, no selecting favorable threshold",
                      "sensitivity":"calendar-year delete-one min100 remaining, alert count fraction differences no confidence intervals or significance",
                      "vintage":"latest revised archive, observation-label lag only; next-business-day publication and possible revisions mean no verified historical first-issue clock or as-issued"},
            "coverage":{"union_labels":len(axis),"clean_joint":len(clean),"states":dict(Counter(status.values()))},
            "windows":[window(axis,clean,status,a,b) for a,b in WINDOWS],
            "claims":{"forecast":False,"calibrated_stress":False,"causality":False,"as_issued":False,
                      "statistical_significance":False,"actual_orders":False,"raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
