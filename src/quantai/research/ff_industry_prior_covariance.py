"""Fixed prior-window covariance accounting of industry weighting and BTC series."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.research import btc_regional_factor_attribution as btc
from quantai.research import ff_industry_weighting_context as ind

LOOKBACK=36
LAG=2
TECH=("Hardw","Softw","Chips")
CONTROL=("Util","Oil","Banks")
GROUPS={f"{kind}_{w}":tuple(f"{c}_{w}" for c in labels) for kind,labels in (("tech",TECH),("control",CONTROL)) for w in ("VW","EW")}
GROUPS.update({f"{k}_BTC":(*v,"BTC") for k,v in tuple(GROUPS.items())})


def panel(industry:dict,prices:dict)->dict:
    out={}
    for m in ind.axis("month"):
        p=btc.btc_month(prices,m)
        rows={c:ind.row(industry,m,c) for c in ind.SELECT}
        if p is None or any(v is None for v in rows.values()):
            continue
        out[m]={"BTC":p,**{f"{c}_{w}":v[i] for c,v in rows.items() for i,w in enumerate(("VW","EW"))}}
    return out


def risk_account(rows:list[tuple[int,...]])->dict:
    if len(rows)!=LOOKBACK or not rows or len(rows[0]) not in (3,4):
        raise ValueError("fixed risk support")
    dim=len(rows[0])
    if any(len(r)!=dim or any(type(v) is not int for v in r) for r in rows):
        raise ValueError("integer bp rows")
    n=len(rows)
    cols=list(zip(*rows,strict=True))
    sums=[sum(c) for c in cols]
    cov=[[Fraction(n*sum(a*b for a,b in zip(cols[i],cols[j],strict=True))-sums[i]*sums[j],n*n)
          for j in range(dim)] for i in range(dim)]
    diag=sum(cov[i][i] for i in range(dim))/(dim*dim)
    cross=sum(cov[i][j] for i in range(dim) for j in range(dim) if i!=j)/(dim*dim)
    total=diag+cross
    mean=sum(sums)/Fraction(n*dim)
    mean_individual=sum(cov[i][i] for i in range(dim))/dim
    contributions=tuple(sum(cov[i])/Fraction(dim*dim) for i in range(dim))
    if total<0 or total>mean_individual or sum(contributions)!=total:
        raise ValueError("covariance identity")
    return {"mean":mean,"variance":total,"diagonal":diag,"cross":cross,
            "mean_individual_variance":mean_individual,"row_contributions":contributions,
            "var_reduction_vs_mean_individual":mean_individual-total}


def target_account(source:dict,m:date,labels:tuple)->dict|None:
    needed=[btc.shift(m,-LAG-i) for i in range(LOOKBACK)]
    if m not in source or any(d not in source for d in needed):
        return None
    if labels not in GROUPS.values():
        raise ValueError("fixed group")
    rows=[tuple(source[d][k] for k in labels) for d in needed]
    out=risk_account(rows)
    # Current realized simple mean of reported returns, not an executed portfolio.
    now=Fraction(sum(source[m][k] for k in labels),len(labels))
    deviation=(now-out["mean"])**2
    out["current_squared_centered_bp2"]=deviation
    # Fixed descriptive two-SD exceedance, no Gaussian/coverage promise.
    out["beyond_two_prior_sd"]=deviation>4*out["variance"]
    return out


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def summary(rows:list[dict],btc_added:bool)->dict:
    n=len(rows)
    if not n:
        return {"n":0,"mean_variance_bp2":None}
    fields=("variance","diagonal","cross","mean_individual_variance","var_reduction_vs_mean_individual",
            "current_squared_centered_bp2")
    result={"n":n,**{f"mean_{k}_bp2":rat(sum(r[k] for r in rows)/n) for k in fields},
            "median_variance_bp2":rat(median([r["variance"] for r in rows])),
            "negative_cross_count":sum(r["cross"]<0 for r in rows),
            "zero_variance_count":sum(r["variance"]==0 for r in rows),
            "beyond_two_prior_sd_count":sum(r["beyond_two_prior_sd"] for r in rows),
            "mean_relative_variance_reduction_fraction":rat(sum((r["var_reduction_vs_mean_individual"]/r["mean_individual_variance"]
                for r in rows if r["mean_individual_variance"]>0),Fraction(0))/sum(r["mean_individual_variance"]>0 for r in rows))
                if any(r["mean_individual_variance"]>0 for r in rows) else None}
    if btc_added:
        result["BTC_row_contribution_mean_bp2"]=rat(sum(r["row_contributions"][-1] for r in rows)/n)
        result["BTC_row_contribution_negative_count"]=sum(r["row_contributions"][-1]<0 for r in rows)
        result["BTC_row_contribution_above_total_variance_count"]=sum(r["row_contributions"][-1]>r["variance"] for r in rows)
    return result


def contrast(a:list[dict],b:list[dict])->dict:
    if len(a)!=len(b):
        raise ValueError("same-support contrast")
    d=[y["variance"]-x["variance"] for x,y in zip(a,b,strict=True)]
    return {"n":len(d),"second_minus_first_prior_variance_positive":sum(v>0 for v in d),
            "second_minus_first_prior_variance_negative":sum(v<0 for v in d),
            "ties":sum(v==0 for v in d),"mean_second_minus_first_prior_variance_bp2":rat(sum(d)/len(d)) if d else None}


def window(source:dict,start:date,end:date)->dict:
    if (start,end) not in btc.WINDOWS:
        raise ValueError("fixed prior study window")
    months=[]
    m=start
    while m<=end:
        months.append(m)
        m=btc.shift(m,1)
    all_rows={k:{m:v for m in months if (v:=target_account(source,m,labels)) is not None} for k,labels in GROUPS.items()}
    common=sorted(set.intersection(*(set(r) for r in all_rows.values())))
    rows={k:[a[m] for m in common] for k,a in all_rows.items()}
    pairs=[("tech_VW","tech_EW"),("control_VW","control_EW"),("tech_VW_BTC","tech_EW_BTC"),
           ("control_VW_BTC","control_EW_BTC"),("tech_VW","tech_VW_BTC"),("tech_EW","tech_EW_BTC"),
           ("control_VW","control_VW_BTC"),("control_EW","control_EW_BTC")]
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(months),"all_groups_common":len(common),
            "ineligible_rolling":len(months)-len(common),"groups":{k:summary(v,k.endswith("_BTC")) for k,v in rows.items()},
            "fixed_contrasts":{f"{a}_to_{b}":contrast(rows[a],rows[b]) for a,b in pairs},
            "historical_as_issued_eligible":0}


def receipt_bytes(industry_root:Path,btc_root:Path)->bytes:
    industry,_=ind.load(industry_root)
    prices=btc.load_btc(btc_root)
    source=panel(industry,prices)
    result={"schema":"quantai-industry-prior-covariance-v1","classification":"private noncommercial illustrative series covariance accounting; no portfolio or forecast",
            "pins":{"industry_receipt":ind.RECEIPT_SHA,"industry":ind.SHA,"BTC":btc.BTC_SHA,
                    "rights":"Fama/French copyright, commercial rights unverified; Coin Metrics CC BY-NC4.0; private only"},
            "method":{"groups":GROUPS,"units":"integer bp reported industry total returns and BTC price-only returns; monthly labels do not equal actual close clocks",
                      "weights":"fixed equal arithmetic average of 3 series, or 4 when BTC included; illustrative, not executed investable portfolio or recommendation",
                      "window":"36 exact contiguous calendar months ending t-2, no target or t-1 in covariance; common complete six industry VW/EW and BTC support",
                      "covariance":"population centered covariance n denominator exact rational; variance w'Cw, diagonal/cross and row covariance contributions exact; no positive-definite repair or HHI",
                      "variance_reduction":"mean single-series variance minus equal-average variance, algebraic nonnegative contrast not expected diversification benefit or concentration estimate",
                      "realized":"current observed equal-average deviation from prior mean, squared and count above 4 prior variance; descriptive threshold, not prediction or calibrated coverage",
                      "vintage":"revised latest source files captured later, observation label lag only, no historical as-issued proof; fixed previously examined cohorts"},
            "source_common_month_labels":len(source),
            "windows":[window(source,a,b) for a,b in btc.WINDOWS],
            "claims":{"pure_AI":False,"portfolio_execution":False,"forecast":False,"causality":False,"as_issued":False,
                      "orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
