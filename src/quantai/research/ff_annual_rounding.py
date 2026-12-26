"""Native emerging annual vs monthly market/RF rounding-feasibility audit."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.data import global_factor_source as ff

HALF=Fraction(1,200)
QUANTITIES=("market_total","risk_free","market_excess")
WINDOWS=((1990,2001),(2002,2013),(2014,2025))
SPREADS=("SMB","HML","RMW","CMA")


def quote(v:Decimal)->tuple[Fraction,Fraction,Fraction]:
    if type(v) is not Decimal or not v.is_finite() or v*100!=(v*100).to_integral_value():
        raise ValueError("printed two-decimal percentage")
    c=Fraction(v)
    return c-HALF,c,c+HALF


def combine(a:tuple,b:tuple)->tuple:
    return tuple(x+y for x,y in zip(a,b,strict=True))


def growth(rows:list[tuple])->tuple:
    if len(rows)!=12:
        raise ValueError("twelve exact monthly observations")
    out=[Fraction(1)]*3
    for row in rows:
        for k,v in enumerate(row):
            if 1+v/100<=0:
                raise ValueError("gross-return rounding interval not strictly positive")
            out[k]*=1+v/100
    return tuple((v-1)*100 for v in out)


def subtract_conservative(a:tuple,b:tuple)->tuple:
    return a[0]-b[2],a[1]-b[1],a[2]-b[0]


def interval_state(a:tuple,b:tuple)->str:
    if a[0]>a[1] or a[1]>a[2] or b[0]>b[1] or b[1]>b[2]:
        raise ValueError("ordered interval and point required")
    if a[2]<b[0]:
        return "monthly_below_annual"
    if b[2]<a[0]:
        return "monthly_above_annual"
    return "rounding_not_ruled_out"


def central_state(a:tuple,b:tuple)->str:
    if a[1]==b[1]:
        return "exact_equal"
    return "equal_after_cent_rounding" if round(a[1]*100)==round(b[1]*100) else "different_after_cent_rounding"


def annual_comparison(monthly:dict,annual:dict,year:int)->dict:
    if type(year) is not int or not 1990<=year<=2025:
        raise ValueError("registered source year")
    dates=[date(year,m,1) for m in range(1,13)]
    rows=[monthly.get(d) for d in dates]
    annual_row=annual.get(date(year,1,1))
    if any(r is not None and set(r)!=set(ff.FACTORS) for r in (*rows,annual_row)):
        raise ValueError("exact native factor schema")
    available={k:sum(r is not None and r[k] is not None for r in rows) for k in ff.FACTORS}
    native_annual={k:annual_row is not None and annual_row[k] is not None for k in ff.FACTORS}
    out={"monthly_rows":sum(r is not None for r in rows),"monthly_factor_counts":available,"annual_present":native_annual,
         "states":{k:"withheld" for k in QUANTITIES},"central":{k:"withheld" for k in QUANTITIES}}
    rf_ok=available["RF"]==12 and native_annual["RF"]
    market_ok=rf_ok and available["Mkt-RF"]==12 and native_annual["Mkt-RF"]
    if rf_ok:
        rf=growth([quote(r["RF"]) for r in rows])
        ar=quote(annual_row["RF"])
        out["states"]["risk_free"]=interval_state(rf,ar)
        out["central"]["risk_free"]=central_state(rf,ar)
    if market_ok:
        total=growth([combine(quote(r["Mkt-RF"]),quote(r["RF"])) for r in rows])
        ae=quote(annual_row["Mkt-RF"])
        at=combine(ae,ar)
        excess=subtract_conservative(total,rf)
        out["states"]["market_total"]=interval_state(total,at)
        out["states"]["market_excess"]=interval_state(excess,ae)
        out["central"]["market_total"]=central_state(total,at)
        out["central"]["market_excess"]=central_state(excess,ae)
    return out


def window(monthly:dict,annual:dict,start:int,end:int)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed windows")
    rows=[annual_comparison(monthly,annual,y) for y in range(start,end+1)]
    states={k:Counter(r["states"][k] for r in rows) for k in QUANTITIES}
    central={k:Counter(r["central"][k] for r in rows) for k in QUANTITIES}
    status=("withheld","rounding_not_ruled_out","monthly_below_annual","monthly_above_annual")
    return {"start_year":start,"end_year":end,"years":len(rows),
            "native_12_month_label_years":sum(r["monthly_rows"]==12 for r in rows),
            "interval_states":{k:{s:states[k][s] for s in status} for k in QUANTITIES},
            "point_comparison":{k:{s:central[k][s] for s in ("withheld","exact_equal","equal_after_cent_rounding","different_after_cent_rounding")} for k in QUANTITIES},
            "all_three_rounding_not_ruled_out_years":sum(all(r["states"][k]=="rounding_not_ruled_out" for k in QUANTITIES) for r in rows),
            "spread_support_only_no_reconstruction":{k:{
                "full_monthly_years":sum(r["monthly_factor_counts"][k]==12 for r in rows),
                "native_annual_years":sum(r["annual_present"][k] for r in rows),
                "full_monthly_but_missing_annual_years":sum(r["monthly_factor_counts"][k]==12 and not r["annual_present"][k] for r in rows),
                "native_annual_but_incomplete_monthly_years":sum(r["monthly_factor_counts"][k]!=12 and r["annual_present"][k] for r in rows)}
                for k in SPREADS}}


def receipt_bytes(root:Path)->bytes:
    source=ff.load_sources(root)["emerging"]
    result={"schema":"quantai-emerging-annual-rounding-audit-v1",
            "classification":"actual native cross-frequency rounding feasibility, descriptive private research",
            "source":{"receipt_sha256":ff.RECEIPT_SHA256,"payload_pins":{s.key:s.sha256 for s in ff.SPECS},
                      "catalog":ff.CATALOG_URL,"methodology":ff.EMERGING_URL,"rights":"copyright Kenneth R. French, provider/third-party rights retained, local research only"},
            "method":{"units":"simple USD percentage return; market total = market excess + risk-free return",
                      "rounding":"hypothetical nearest hundredth each printed field plus/minus 0.005 pp closed bounds; no claim provider actual rounding procedure",
                      "compound":"exact rational positive gross factor products of twelve monthly lower, central and upper values, minus one times 100",
                      "annual":"native annual printed values independently bounded; market total adds two intervals; point equality compared before and after ties-to-even cent-pp rounding",
                      "excess":"monthly total lower minus RF upper, total upper minus RF lower. Conservative dependence-ignorant outer interval; overlap is not proof of reconciliation",
                      "spreads":"SMB/HML/RMW/CMA support only, no leg return/rebalancing reconstruction",
                      "missingness":"twelve exact month-start labels and matching annual row, no imputation; RF can be assessed separately",
                      "limits":"actual latest edition only, no original publication history, differing frequency portfolios or methods may explain disjoint intervals; not a provider error finding"},
            "native_month_labels":len(source.monthly),"native_annual_labels":len(source.annual),
            "windows":[window(source.monthly,source.annual,a,b) for a,b in WINDOWS],
            "claims":{"forecast":False,"provider_error":False,"as_issued":False,"actual_orders":False,"commercial_clearance":False,"financial_values_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
