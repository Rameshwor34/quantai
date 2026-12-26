"""Hypothetical missingness stress on actual prior BTC empirical downside tail."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from pathlib import Path

from quantai.research import btc_regional_factor_attribution as btc
from quantai.research import ff_industry_prior_covariance as prior

N=36
LAG=2
DROP=3
MIN_RETAINED_BLOCK=24
ORIGINAL_SHA="45751ab2a2f665049d16f0c660137e8084274eaf5dd1d672c31f9043d0eef45e"
SCENARIOS=("recent_calendar_outage","high_abs_tech_VW_outage","worst_BTC_adversarial_outage")
METHODS=("available_only","zero_fill")


def tail(values:list[int])->tuple[int,Fraction,int]:
    if len(values) not in (N,N-DROP) or any(type(v) is not int for v in values):
        raise ValueError("fixed integer-bp tail support")
    ordered=sorted(values)
    rank=(len(values)+9)//10
    return ordered[rank-1],Fraction(sum(ordered[:rank]),rank),rank


def prior_axis(m:date)->tuple[date,...]:
    return tuple(btc.shift(m,-LAG-i) for i in range(N-1,-1,-1))


def tech_abs(r:dict)->Fraction:
    return abs(Fraction(sum(r[f"{c}_VW"] for c in prior.TECH),len(prior.TECH)))


def deleted(rows:dict,axis:tuple[date,...],scenario:str)->set[date]:
    if len(axis)!=N or tuple(sorted(axis))!=axis or any(d not in rows for d in axis):
        raise ValueError("strict prior axis")
    if scenario=="recent_calendar_outage":
        return set(axis[-DROP:])
    if scenario=="high_abs_tech_VW_outage":
        return set(sorted(axis,key=lambda d:(-tech_abs(rows[d]),d))[:DROP])
    if scenario=="worst_BTC_adversarial_outage":
        return set(sorted(axis,key=lambda d:(rows[d]["BTC"],d))[:DROP])
    raise ValueError("fixed missingness stress")


def outcome(y:int,q:int,tail_mean:Fraction)->dict:
    return {"threshold":q,"tail_mean":tail_mean,"breach":y<q,"equal":y==q,
            "downside_gap":max(q-y,0)}


def observation(rows:dict,m:date)->dict|None:
    axis=prior_axis(m)
    if m not in rows or any(k not in rows for k in axis):
        return None
    values=[rows[k]["BTC"] for k in axis]
    q,es,rank=tail(values)
    y=rows[m]["BTC"]
    baseline=outcome(y,q,es)
    result={"full":baseline,"full_rank":rank,"scenarios":{}}
    for s in SCENARIOS:
        missing=deleted(rows,axis,s)
        available=[rows[k]["BTC"] for k in axis if k not in missing]
        zero=[rows[k]["BTC"] if k not in missing else 0 for k in axis]
        out={"strict_fail_closed_withheld":True,"removed_n":len(missing)}
        for method,v in (("available_only",available),("zero_fill",zero)):
            qt,et,r=tail(v)
            out[method]={**outcome(y,qt,et),"rank":r}
        result["scenarios"][s]=out
    return result


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def summary(items:list[dict])->dict:
    n=len(items)
    if not n:
        return {"n":0,"scenarios":None}
    base=[x["full"] for x in items]
    result={"n":n,"full":{"mean_threshold_bp":rat(Fraction(sum(x["threshold"] for x in base),n)),
                          "mean_lowest_tail_mean_bp":rat(sum(x["tail_mean"] for x in base)/n),
                          "breach_count":sum(x["breach"] for x in base),
                          "equal_count":sum(x["equal"] for x in base),
                          "mean_downside_gap_bp":rat(Fraction(sum(x["downside_gap"] for x in base),n))},
            "scenarios":{}}
    for s in SCENARIOS:
        result["scenarios"][s]={"strict_fail_closed_withheld":sum(x["scenarios"][s]["strict_fail_closed_withheld"] for x in items)}
        for k in METHODS:
            v=[x["scenarios"][s][k] for x in items]
            d=[a["threshold"]-b["threshold"] for a,b in zip(v,base,strict=True)]
            e=[a["tail_mean"]-b["tail_mean"] for a,b in zip(v,base,strict=True)]
            result["scenarios"][s][k]={"mean_threshold_difference_bp":rat(Fraction(sum(d),n)),
                 "mean_abs_threshold_difference_bp":rat(Fraction(sum(map(abs,d)),n)),
                 "threshold_up_same_down":[sum(x>0 for x in d),sum(x==0 for x in d),sum(x<0 for x in d)],
                 "tail_mean_up_same_down":[sum(x>0 for x in e),sum(x==0 for x in e),sum(x<0 for x in e)],
                 "mean_tail_mean_difference_bp":rat(sum(e)/n),
                 "breach_count":sum(a["breach"] for a in v),
                 "full_not_breaching_to_stress_breaching":sum(a["breach"] and not b["breach"] for a,b in zip(v,base,strict=True)),
                 "full_breaching_to_stress_not_breaching":sum(b["breach"] and not a["breach"] for a,b in zip(v,base,strict=True)),
                 "mean_downside_gap_difference_bp":rat(Fraction(sum(a["downside_gap"]-b["downside_gap"] for a,b in zip(v,base,strict=True)),n))}
    return result


def year_delete(items:dict)->dict:
    values={(s,k):[] for s in SCENARIOS for k in METHODS}
    blocks=[]
    for y in sorted({m.year for m in items}):
        kept=[r for m,r in items.items() if m.year!=y]
        ok=len(kept)>=MIN_RETAINED_BLOCK
        blocks.append({"omitted_year":y,"remaining_n":len(kept),"descriptive_support":ok})
        if ok:
            rec=summary(kept)["scenarios"]
            for s,k in values:
                values[s,k].append(Fraction(*rec[s][k]["mean_threshold_difference_bp"]))
    return {"blocks":blocks,"ranges_not_confidence_intervals":{"|".join(k):{"min":rat(min(v)),"max":rat(max(v)),
            "positive":sum(x>0 for x in v),"nonpositive":sum(x<=0 for x in v)} if v else None for k,v in values.items()}}


def window(rows:dict,start:date,end:date)->dict:
    if (start,end) not in btc.WINDOWS:
        raise ValueError("fixed window")
    axis=[]
    m=start
    while m<=end:
        axis.append(m)
        m=btc.shift(m,1)
    items={m:r for m in axis if (r:=observation(rows,m)) is not None}
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(axis),
            "full_prior_common":len(items),"ineligible":len(axis)-len(items),
            "comparisons_on_same_support":summary(list(items.values())),
            "year_delete":year_delete(items),"historical_as_issued_eligible":0}


def receipt_bytes(industry_root:Path,btc_root:Path)->bytes:
    original=prior.receipt_bytes(industry_root,btc_root)
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA:
        raise ValueError("original industry covariance receipt changed")
    panel,_=prior.ind.load(industry_root)
    prices=btc.load_btc(btc_root)
    rows=prior.panel(panel,prices)
    result={"schema":"quantai-btc-tail-missingness-v1",
            "classification":"actual historical inputs with explicitly hypothetical missingness stress; not a risk forecast",
            "pins":{"original_prior_covariance":ORIGINAL_SHA,"industry":prior.ind.SHA,"industry_receipt":prior.ind.RECEIPT_SHA,
                    "BTC":btc.BTC_SHA,"rights":"Coin Metrics CC BY-NC4.0; Fama/French copyright and downstream commercial restrictions unverified; local research only"},
            "method":{"baseline":"36 exact contiguous common prior calendar months ending t-2; BTC price-only monthly bp; empirical lower 10% nearest-rank and average lowest rank observations",
                      "stress":"delete 3 prior rows: last3 calendar, highest absolute equal average tech VW series, worst BTC returns (adversarial), fixed ties earliest calendar",
                      "comparators":"deliberately flawed available-only / zero-fill after hypothetical removal; strict production-style fail-closed withholds all; no observed source outage claim",
                      "tail":"ceil(10% n) order statistic, average smallest rank not fractional expected shortfall; realized target strictly below threshold breach, ties separate and downside gap",
                      "support":"same complete original target and prior data for all stresses/methods, no compression across actual gaps or new asset selection",
                      "blocks":"fixed calendar-year delete-one min24, descriptive threshold difference ranges no inference",
                      "vintage":"current revised archive previously examined fixed windows; hypothetical adverse deletion is post-observation stress, never real missingness mechanism or forecast"},
            "source_common_month_labels":len(rows),"windows":[window(rows,a,b) for a,b in btc.WINDOWS],
            "claims":{"actual_outages_observed":False,"forecast":False,"calibrated_risk":False,"as_issued":False,
                      "pristine_holdout":False,"causality":False,"actual_orders":False,"raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
