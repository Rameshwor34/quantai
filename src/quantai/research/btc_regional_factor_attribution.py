"""BTC and global equity market-factor rolling retrospective attribution (noncommercial)."""
from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import global_factor_source as ff
from quantai.research import fed_h10_broad_reference as pins

BTC_SHA="0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3"
BTC_BYTES=2488849
BTC_FIRST,BTC_LAST=date(2009,1,3),date(2026,5,24)
REGIONS=(*ff.DAILY_REGIONS,"emerging")
WINDOWS=((date(2015,1,1),date(2019,12,1)),(date(2020,1,1),date(2022,12,1)),
         (date(2023,1,1),date(2026,4,1)))
LOOKBACK=36
LAG=2
SCALE=100  # integer basis points per percentage point


def shift(m:date,n:int)->date:
    if m.day!=1:
        raise ValueError("month start label")
    y,mo=divmod(m.year*12+m.month-1+n,12)
    return date(y,mo+1,1)


def parse_btc(raw:bytes)->dict[date,Fraction|None]:
    if not 0<len(raw)<=3_000_000:
        raise ValueError("BTC byte bound")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8")))
    headers=reader.fieldnames or []
    if len(headers)!=32 or len(set(headers))!=len(headers) or headers[0]!="time" or "PriceUSD" not in headers:
        raise ValueError("native BTC header")
    out={}
    for r in reader:
        if None in r or any(v is None for v in r.values()):
            raise ValueError("malformed BTC row")
        d=date.fromisoformat(r["time"])
        if d.isoformat()!=r["time"] or d in out or len(out)>=7000:
            raise ValueError("duplicate or malformed BTC date")
        s=r["PriceUSD"]
        try:
            v=Decimal(s) if s else None
        except InvalidOperation as exc:
            raise ValueError("BTC price grammar") from exc
        if v is not None and (not v.is_finite() or not 0<v<=10_000_000 or len(s)>40 or abs(v.as_tuple().exponent)>30):
            raise ValueError("BTC positive finite price bound")
        out[d]=Fraction(v) if v is not None else None
    expected=tuple(BTC_FIRST+timedelta(days=i) for i in range((BTC_LAST-BTC_FIRST).days+1))
    if tuple(out)!=expected:
        raise ValueError("BTC native calendar coverage/order")
    return out


def load_btc(root:Path)->dict:
    raw=pins.read_pin(root/"btc.csv",BTC_SHA,3_000_000)
    if len(raw)!=BTC_BYTES:
        raise ValueError("BTC exact byte count")
    return parse_btc(raw)


def btc_month(panel:dict,m:date)->int|None:
    n=calendar.monthrange(m.year,m.month)[1]
    days=[m+timedelta(days=i) for i in range(-1,n)]
    p=[panel.get(d) for d in days]
    if any(v is None or v<=0 for v in p):
        return None
    return round(10_000*(p[-1]/p[0]-1))


def month_pairs(sources:dict,btc:dict)->tuple[dict,dict]:
    ff_months={}
    coverage={}
    for r in REGIONS:
        if r in ff.DAILY_REGIONS:
            ff_months[r],coverage[r]=ff.aggregate_daily(sources[r].daily)
        else:
            ff_months[r]=sources[r].monthly
            coverage[r]={"native_monthly_labels":len(ff_months[r])}
    out={r:{} for r in REGIONS}
    counts=Counter()
    m=date(2011,1,1)
    end=date(2026,5,1)
    while m<=end:
        price=btc_month(btc,m)
        counts["candidate_calendar_months"]+=1
        counts["complete_BTC_months"]+=price is not None
        for r in REGIONS:
            f=ff_months[r].get(m)
            if price is None or f is None or f["Mkt-RF"] is None or f["RF"] is None:
                continue
            # Both input returns in rounded bp; BTC price-only excess uses source RF.
            x=round(Fraction(f["Mkt-RF"])*SCALE)
            rf=round(Fraction(f["RF"])*SCALE)
            out[r][m]=(x,price-rf)
            counts[f"joint_{r}_months"]+=1
        m=shift(m,1)
    return out,{"counts":dict(counts),"factor_aggregation":coverage}


def fit(pairs:list[tuple[int,int]])->tuple[Fraction,Fraction,Fraction]|None:
    if len(pairs)!=LOOKBACK:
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
    alpha=mean-beta*Fraction(sx,n)
    return alpha,beta,mean


def row(panel:dict,m:date)->tuple[Fraction,Fraction,Fraction]|None:
    # Fit exactly 36 calendar labels ending t-2, no compression across missing.
    needed=[shift(m,-LAG-i) for i in range(LOOKBACK)]
    if m not in panel or any(k not in panel for k in needed):
        return None
    params=fit([panel[k] for k in needed])
    if params is None:
        return None
    alpha,beta,mean=params
    x,y=panel[m]
    # Same-month realized x used for attribution, not known at target decision time.
    return beta,Fraction(y)-mean,Fraction(y)-alpha-beta*x


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def stats(items:list[tuple[Fraction,Fraction,Fraction]])->dict:
    n=len(items)
    if not n:
        return {"n":0,"beta_median":None,"mean_abs_baseline_bp":None,"mean_abs_factor_residual_bp":None}
    b,base,res=(list(q) for q in zip(*items,strict=True))
    mae0=sum(map(abs,base))/n
    mae1=sum(map(abs,res))/n
    return {"n":n,"beta_median":rat(median(b)),"beta_min":rat(min(b)),"beta_max":rat(max(b)),
            "beta_positive_count":sum(x>0 for x in b),"beta_negative_count":sum(x<0 for x in b),
            "mean_abs_baseline_bp":rat(mae0),"mean_abs_factor_residual_bp":rat(mae1),
            "paired_mean_abs_difference_bp":rat(mae1-mae0),
            "mean_squared_baseline_bp2":rat(sum(x*x for x in base)/n),
            "mean_squared_factor_residual_bp2":rat(sum(x*x for x in res)/n),
            "factor_abs_residual_less_equal_greater":[sum(abs(y)<abs(x) for x,y in zip(base,res,strict=True)),
               sum(abs(y)==abs(x) for x,y in zip(base,res,strict=True)),sum(abs(y)>abs(x) for x,y in zip(base,res,strict=True))]}


def compare(panels:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    axis=[]
    m=start
    while m<=end:
        axis.append(m)
        m=shift(m,1)
    rows={r:{m:y for m in axis if (y:=row(panels[r],m)) is not None} for r in REGIONS}
    common=set.intersection(*(set(p) for p in rows.values()))
    result={"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(axis),
            "four_region_common":len(common),"regions":{},"historical_as_issued_eligible":0}
    for r in REGIONS:
        group=rows[r]
        result["regions"][r]={"own_support":stats(list(group.values())),
                              "all_region_common_support":stats([group[m] for m in sorted(common)]),
                              "missing_or_ineligible_rolling":len(axis)-len(group)}
    return result


def receipt_bytes(btc_root:Path,ff_root:Path)->bytes:
    btc=load_btc(btc_root)
    sources=ff.load_sources(ff_root)
    panels,coverage=month_pairs(sources,btc)
    result={"schema":"quantai-btc-regional-factor-attribution-v1",
            "classification":"local noncommercial retrospective attribution; current archive, not a forecast",
            "pins":{"BTC_sha256":BTC_SHA,"BTC_source":"https://github.com/coinmetrics/data",
                    "FF_receipt_sha256":ff.RECEIPT_SHA256,"FF_archives":{s.key:s.sha256 for s in ff.SPECS},
                    "rights":"Coin Metrics CC BY-NC4.0 with attribution; Fama-French downstream commercial rights unverified; no raw redistribution or commercial clearance"},
            "coverage":{"BTC_native_labels":len(btc),"BTC_positive_price_labels":sum(x is not None for x in btc.values()),
                        "BTC_start":BTC_FIRST.isoformat(),"BTC_last":BTC_LAST.isoformat(),**coverage},
            "method":{"units":"integer bp (ties-to-even) from full UTC-labelled calendar BTC price-only return, excess over source RF; regional USD equity total-market excess; not equivalent assets or clocks",
                      "equity":"developed/Europe/Japan complete provider weekday-label daily market and RF compounded separately, emerging native monthly; rounded daily precision differs from native",
                      "fit":"single region exact rational OLS with intercept, 36 exact consecutive calendar months ending t-2; prior mean BTC excess on same rows baseline; no tuning, no refit on target",
                      "attribution":"realized SAME-month equity factor used for ex-post attribution residual only; not a feature available at start of target, no forecasting claim; not independent portfolios",
                      "availability":"observation labels and fixed two-month exclusion only; current archive revised historical vintages unverified; capture-only historical support zero",
                      "scope":"fixed 2015-19/2020-22/2023-Apr2026 windows; separate regional outcomes, common support and no best model selection"},
            "windows":[compare(panels,a,b) for a,b in WINDOWS],
            "claims":{"as_issued":False,"forecast":False,"causality":False,"investable_strategy":False,
                      "actual_orders":False,"raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
