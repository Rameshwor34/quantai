"""Fixed BTC regional-factor residual scale comparison; noncommercial ex-post intervals."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from pathlib import Path

from quantai.data import global_factor_source as ff
from quantai.research import btc_regional_factor_attribution as native

TRAIN=24
CAL=12
END_LAG=2
RANK=11
MIN_BLOCK=24
MODES=("unconditional","aligned_ex_post","older_12m")
ORIGINAL_SHA="17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5"


def fit(pairs:list[tuple[int,int]])->tuple[Fraction,Fraction,Fraction]|None:
    if len(pairs)!=TRAIN or any(type(x) is not int or type(y) is not int for x,y in pairs):
        return None
    n=len(pairs)
    sx=sum(x for x,_ in pairs)
    sy=sum(y for _,y in pairs)
    xx=sum(x*x for x,_ in pairs)
    xy=sum(x*y for x,y in pairs)
    den=n*xx-sx*sx
    if den<=0:
        return None
    beta=Fraction(n*xy-sx*sy,den)
    mean=Fraction(sy,n)
    return mean-beta*Fraction(sx,n),beta,mean


def center(params:tuple[Fraction,Fraction,Fraction],panel:dict,m:date,mode:str)->Fraction|None:
    a,b,mean=params
    if mode=="unconditional":
        return mean
    if mode not in MODES:
        raise ValueError("fixed center mode")
    d=m if mode=="aligned_ex_post" else native.shift(m,-12)
    if d not in panel:
        return None
    return a+b*panel[d][0]


def radius(values:list[Fraction])->Fraction:
    if len(values)!=CAL or any(x<0 for x in values):
        raise ValueError("fixed 12 absolute calibration residuals")
    return sorted(values)[RANK-1]


def interval(y:Fraction,c:Fraction,r:Fraction)->dict:
    if r<0:
        raise ValueError("nonnegative radius")
    lo,hi=c-r,c+r
    excess=max(lo-y,y-hi,Fraction(0))
    # Central 90% interval score; here ex-post conditional diagnostic only.
    return {"width":hi-lo,"score":hi-lo+20*excess,"covered":lo<=y<=hi,
            "below":y<lo,"above":y>hi,"abs_residual":abs(y-c)}


def observation(panel:dict,m:date)->dict|None:
    cal=[native.shift(m,-END_LAG-i) for i in range(CAL)]
    train=[native.shift(m,-END_LAG-CAL-i) for i in range(TRAIN)]
    if m not in panel or any(k not in panel for k in (*train,*cal)):
        return None
    p=fit([panel[k] for k in train])
    if p is None:
        return None
    out={}
    y=Fraction(panel[m][1])
    for mode in MODES:
        centers=[center(p,panel,k,mode) for k in cal]
        target_center=center(p,panel,m,mode)
        if target_center is None or any(c is None for c in centers):
            return None
        r=radius([abs(Fraction(panel[k][1])-c) for k,c in zip(cal,centers,strict=True)])
        out[mode]=interval(y,target_center,r)
    return out


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def stats(items:list[dict])->dict:
    n=len(items)
    if not n:
        return {"n":0,"modes":None}
    base=[x["unconditional"]["score"] for x in items]
    out={"n":n,"modes":{}}
    for k in MODES:
        values=[x[k] for x in items]
        d=[v["score"]-b for v,b in zip(values,base,strict=True)]
        coverage=sum(v["covered"] for v in values)
        out["modes"][k]={"coverage_n":coverage,"coverage_fraction":rat(Fraction(coverage,n)),
                         "below_n":sum(v["below"] for v in values),"above_n":sum(v["above"] for v in values),
                         "mean_width_bp":rat(sum(v["width"] for v in values)/n),
                         "mean_abs_residual_bp":rat(sum(v["abs_residual"] for v in values)/n),
                         "mean_interval_score_bp":rat(sum(v["score"] for v in values)/n),
                         "paired_score_difference_vs_unconditional_bp":rat(sum(d)/n),
                         "wins_ties_losses_vs_unconditional":[sum(x<0 for x in d),sum(x==0 for x in d),sum(x>0 for x in d)]}
    return out


def block_delete(rows:dict)->dict:
    values={k:[] for k in MODES}
    blocks=[]
    for year in sorted({m.year for m in rows}):
        kept=[r for m,r in rows.items() if m.year!=year]
        ok=len(kept)>=MIN_BLOCK
        blocks.append({"omitted_year":year,"remaining_n":len(kept),"descriptive_support":ok})
        if ok:
            a=stats(kept)["modes"]
            for k,v in a.items():
                values[k].append(Fraction(*v["paired_score_difference_vs_unconditional_bp"]))
    return {"blocks":blocks,"ranges_not_intervals":{k:{"min":rat(min(v)),"max":rat(max(v)),
            "negative":sum(x<0 for x in v),"nonnegative":sum(x>=0 for x in v)} if v else None for k,v in values.items()}}


def window(panels:dict,start:date,end:date)->dict:
    if (start,end) not in native.WINDOWS:
        raise ValueError("fixed evaluation windows")
    axis=[]
    m=start
    while m<=end:
        axis.append(m)
        m=native.shift(m,1)
    own={region:{m:r for m in axis if (r:=observation(panels[region],m)) is not None} for region in native.REGIONS}
    common=sorted(set.intersection(*(set(v) for v in own.values())))
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(axis),
            "all_region_mode_common":len(common),"own_support":{k:len(v) for k,v in own.items()},
            "regions":{k:{"same_support":stats([v[m] for m in common]),"year_delete":block_delete({m:v[m] for m in common})}
                        for k,v in own.items()},"historical_as_issued_eligible":0}


def receipt_bytes(btc_root:Path,ff_root:Path)->bytes:
    original=native.receipt_bytes(btc_root,ff_root)
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA:
        raise ValueError("original native receipt changed")
    prices=native.load_btc(btc_root)
    sources=ff.load_sources(ff_root)
    panels,_=native.month_pairs(sources,prices)
    result={"schema":"quantai-btc-factor-residual-scale-v1",
            "classification":"actual prior-fit/calibration retrospective conditional residual-scale diagnostic, not interval forecasting",
            "pins":{"original_native_receipt":ORIGINAL_SHA,"BTC":native.BTC_SHA,"FF_receipt":ff.RECEIPT_SHA256,
                    "rights":"Coin Metrics CC BY-NC4.0; French source copyright and downstream terms unverified; local private research"},
            "method":{"split":"24 exact prior calendar training, next12 exact calibration ending t-2; no target/t-1 labels, no searching outside or refitting after calibration",
                      "centers":"prior mean unconditional; fixed 24-fit OLS and observed same-month factor ex-post; same coefficients using older12m factor negative control",
                      "radius":"separate fixed rank11 of12 absolute calibration residuals per mode; symmetric interval, not valid conformal under serial dependence or coverage guarantee",
                      "score":"width +20*outside_distance (nominal central90 interval score), exact coverage and tails, paired same-support difference vs unconditional; not forecast verification",
                      "support":"all four regions and modes same complete target rows, exclude missing prior/stale labels, no compressed history; overlapping regional portfolios not independent",
                      "blocks":"calendar year delete-one minimum24 remaining, descriptive ranges not CI or significance",
                      "vintage":"latest revised archived data, previously inspected windows 2015-19/2020-22/2023-Apr26; target same-month factor unavailable before realization, no prospective claim"},
            "windows":[window(panels,a,b) for a,b in native.WINDOWS],
            "claims":{"forecast":False,"calibrated_90_percent":False,"as_issued":False,"pristine_holdout":False,
                      "causality":False,"statistical_significance":False,"actual_orders":False,
                      "raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
