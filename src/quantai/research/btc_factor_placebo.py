"""Frozen retrospective BTC factor placebo/temporal-block sensitivity; noncommercial."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from pathlib import Path

from quantai.data import global_factor_source as ff
from quantai.research import btc_regional_factor_attribution as native

ORIGINAL_SHA="17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5"
MODES=("aligned","prior_1m","prior_12m","cycle_12m","cycle_24m")
BLOCK=12
MIN_RETAINED=24


def params(panel:dict,m:date)->tuple[Fraction,Fraction,Fraction]|None:
    needed=[native.shift(m,-native.LAG-i) for i in range(native.LOOKBACK)]
    if m not in panel or any(k not in panel for k in needed):
        return None
    return native.fit([panel[k] for k in needed])


def months(start:date,end:date)->tuple[date,...]:
    if start>end or start.day!=1 or end.day!=1:
        raise ValueError("month bounds")
    out=[]
    m=start
    while m<=end:
        out.append(m)
        m=native.shift(m,1)
    if len(out)>120:
        raise ValueError("window bound")
    return tuple(out)


def row(panel:dict,axis:tuple[date,...],i:int)->dict|None:
    if not 0<=i<len(axis) or len(axis)<36 or tuple(axis)!=months(axis[0],axis[-1]):
        raise ValueError("complete contiguous fixed axis")
    m=axis[i]
    fit=params(panel,m)
    if fit is None:
        return None
    a,b,mean=fit
    prior1=native.shift(m,-1)
    prior12=native.shift(m,-12)
    cycle12=axis[(i+12)%len(axis)]
    cycle24=axis[(i+24)%len(axis)]
    choices={"aligned":m,"prior_1m":prior1,"prior_12m":prior12,"cycle_12m":cycle12,"cycle_24m":cycle24}
    if any(d not in panel for d in choices.values()):
        return None
    y=panel[m][1]
    residual={k:abs(Fraction(y)-a-b*panel[d][0]) for k,d in choices.items()}
    base=abs(Fraction(y)-mean)
    prior=native.row(panel,m)
    if prior is None or prior[0]!=b or abs(prior[1])!=base or abs(prior[2])!=residual["aligned"]:
        raise ValueError("original native arithmetic parity")
    return {"baseline":base,"residual":residual}


def rat(v:Fraction)->list[int]:
    return [v.numerator,v.denominator]


def compare(items:list[dict])->dict:
    n=len(items)
    if not n:
        return {"n":0,"mean_abs_difference_from_baseline_bp":None}
    baseline=[x["baseline"] for x in items]
    aligned=[x["residual"]["aligned"] for x in items]
    result={"n":n,"mean_baseline_abs_bp":rat(sum(baseline)/n),"modes":{}}
    for k in MODES:
        obs=[x["residual"][k] for x in items]
        d=[v-b for v,b in zip(obs,baseline,strict=True)]
        da=[v-b for v,b in zip(obs,aligned,strict=True)]
        result["modes"][k]={"mean_abs_residual_bp":rat(sum(obs)/n),
                            "mean_abs_difference_from_baseline_bp":rat(sum(d)/n),
                            "mean_abs_difference_from_aligned_bp":rat(sum(da)/n),
                            "abs_residual_less_equal_greater_than_baseline":[sum(v<0 for v in d),sum(v==0 for v in d),sum(v>0 for v in d)],
                            "abs_residual_less_equal_greater_than_aligned":[sum(v<0 for v in da),sum(v==0 for v in da),sum(v>0 for v in da)]}
    return result


def block_delete(items:list[dict],axis:tuple[date,...])->dict:
    if len(items)!=len(axis):
        raise ValueError("same-support block axis")
    blocks=[]
    values={k:[] for k in MODES}
    for left in range(0,len(axis),BLOCK):
        stop=min(left+BLOCK,len(axis))
        keep=items[:left]+items[stop:]
        ok=len(keep)>=MIN_RETAINED
        report={"omitted_start":axis[left].isoformat(),"omitted_end":axis[stop-1].isoformat(),
                "omitted_months":stop-left,"remaining_n":len(keep),"descriptive_support":ok}
        if ok:
            x=compare(keep)["modes"]
            report["paired_difference_from_baseline_bp"]={k:v["mean_abs_difference_from_baseline_bp"] for k,v in x.items()}
            for k,v in x.items():
                values[k].append(Fraction(*v["mean_abs_difference_from_baseline_bp"]))
        else:
            report["paired_difference_from_baseline_bp"]=None
        blocks.append(report)
    return {"fixed_block_months":BLOCK,"minimum_remaining":MIN_RETAINED,"blocks":blocks,
            "ranges_not_confidence_intervals":{k:{"min":rat(min(v)),"max":rat(max(v)),
                "negative":sum(x<0 for x in v),"nonnegative":sum(x>=0 for x in v)} if v else None for k,v in values.items()}}


def window(panels:dict,start:date,end:date)->dict:
    if (start,end) not in native.WINDOWS:
        raise ValueError("fixed windows")
    axis=months(start,end)
    rows={r:[row(panels[r],axis,i) for i in range(len(axis))] for r in native.REGIONS}
    support={r:sum(v is not None for v in a) for r,a in rows.items()}
    # Never compress missing months then rotate. Full original cohort only.
    if any(v!=len(axis) for v in support.values()):
        return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(axis),
                "per_region_support":support,"common_complete_axis":False,"comparison":None}
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(axis),
            "per_region_support":support,"common_complete_axis":True,
            "comparison":{r:{"full":compare(a),"delete_contiguous_block":block_delete(a,axis)} for r,a in rows.items()},
            "historical_as_issued_eligible":0}


def receipt_bytes(btc_root:Path,ff_root:Path)->bytes:
    original=native.receipt_bytes(btc_root,ff_root)
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA:
        raise ValueError("original native receipt mismatch: no quiet protocol change")
    prices=native.load_btc(btc_root)
    sources=ff.load_sources(ff_root)
    panels,_=native.month_pairs(sources,prices)
    result={"schema":"quantai-btc-factor-placebo-v1","classification":"private noncommercial retrospective placebo and dependence sensitivity, same previously examined windows",
            "pins":{"original_native_receipt_sha256":ORIGINAL_SHA,"BTC":native.BTC_SHA,"FF_receipt":ff.RECEIPT_SHA256,
                    "rights":"Coin Metrics CC BY-NC4.0; Fama/French rights unverified; no actual values or raw redistribution"},
            "method":{"frozen_fit":"native 36 contiguous prior calendar months ending t-2; exact original receipt parity; never refit or change coefficients for placebo",
                      "actual":"same-month realized factor in ex-post attribution; target monthly BTC excess/reference definition identical",
                      "controls":"replace aligned factor x_t by observed x_t-1 or x_t-12 and circular within-window x_(i+12)modN/x_(i+24)modN; coefficients and target unchanged",
                      "warning":"circular displacements may use future labels and wrap endpoints, intentionally retrospective placebo only, not forecast or as-issued exposure; no probability/exchangeability assumptions",
                      "support":"require full contiguous month axis and complete all four region modes; do not compress gaps or pool overlapping regions",
                      "block":"fixed non-overlapping calendar 12-month blocks anchored at window start (last partial retained), delete each block once, min24 remaining; descriptive ranges not CI/p-values",
                      "metrics":"exact paired abs residual changes versus same prior mean baseline and aligned realized factor, no model/lag/offset selection",
                      "vintage":"original source captures, earlier windows already examined; no historical as-issued, untouched holdout or causal proof"},
            "windows":[window(panels,a,b) for a,b in native.WINDOWS],
            "claims":{"forecast":False,"unseen_holdout":False,"causality":False,"statistical_significance":False,
                      "as_issued":False,"investment_signal":False,"actual_orders":False,"raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
