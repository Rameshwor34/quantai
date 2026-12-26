"""Frozen rolling median CPI/commodity regime negative control, retrospective only."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import bls_macro_source as bls
from quantai.data import worldbank_commodity as wb
from quantai.research import commodity_breadth_context as breadth
from quantai.research import cpi_commodity_delay as previous

LOOKBACK=36
OUTCOME_LAG=2
MIN_TRAIN=24
MIN_REGIME=6
MIN_BLOCK=12
WINDOWS=((date(2023,1,1),date(2024,12,1)),(date(2025,1,1),date(2026,11,1)))
METHODS=("zero","last_t_minus_2","unconditional_median","energy_conditioned_median","older_12m_conditioned_median")
PRIMARY="unconditional_median"
TARGETS=("SA","NSA")


def native_rows(bls_panel:dict,wb_panel:dict)->tuple[dict,dict]:
    rows={}
    cpi={}
    for m in bls.months(date(2017,2,1),bls.LAST):
        y=previous.cpi_change(bls_panel,m)
        if y is None:
            continue
        cpi[m]=y
        x,_=previous.candidate(wb_panel,m,*previous.PRIMARY)
        if x is not None:
            rows[m]={"y":y,"current_regime":breadth.sign(x["current"]["energy"]),
                     "older_regime":breadth.sign(x["older_12m"]["energy"])}
    return rows,cpi


def prior_records(rows:dict,m:date)->list[dict]:
    return [rows[k] for i in range(LOOKBACK) if (k:=bls.shift(m,-OUTCOME_LAG-i)) in rows]


def fixed_median(items:list[int])->Fraction:
    if not items or any(type(x) is not int for x in items):
        raise ValueError("integer bp median input")
    return median([Fraction(x) for x in items])


def estimate(rows:dict,cpi:dict,m:date)->tuple[dict|None,str]:
    if m not in cpi:
        return None,"target_cpi_missing"
    if m not in rows:
        return None,"target_commodity_current_or_placebo_unavailable"
    t=rows[m]
    prior=prior_records(rows,m)
    if len(prior)<MIN_TRAIN:
        return None,"insufficient_fixed_calendar_training"
    if bls.shift(m,-OUTCOME_LAG) not in cpi:
        return None,"last_known_cpi_missing"
    same=[r for r in prior if r["current_regime"]==t["current_regime"]]
    old=[r for r in prior if r["older_regime"]==t["older_regime"]]
    if len(same)<MIN_REGIME or len(old)<MIN_REGIME:
        return None,"sparse_regime_or_placebo_training"
    out={"training_n":len(prior),"same_regime_n":len(same),"older_regime_n":len(old),
         "current_regime":t["current_regime"],"older_regime":t["older_regime"],"targets":{}}
    for k in TARGETS:
        pred={"zero":Fraction(0),"last_t_minus_2":Fraction(cpi[bls.shift(m,-OUTCOME_LAG)][k]),
              "unconditional_median":fixed_median([a["y"][k] for a in prior]),
              "energy_conditioned_median":fixed_median([a["y"][k] for a in same]),
              "older_12m_conditioned_median":fixed_median([a["y"][k] for a in old])}
        y=Fraction(t["y"][k])
        out["targets"][k]={"absolute":{key:abs(y-v) for key,v in pred.items()},
                           "signed":{key:y-v for key,v in pred.items()}}
    return out,"admitted"


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def stats(rows:list[dict],target:str)->dict:
    n=len(rows)
    if not n:
        return {"n":0,"methods":None}
    base=[r["targets"][target]["absolute"][PRIMARY] for r in rows]
    out={"n":n,"methods":{}}
    for k in METHODS:
        e=[r["targets"][target]["absolute"][k] for r in rows]
        s=[r["targets"][target]["signed"][k] for r in rows]
        d=[a-b for a,b in zip(e,base,strict=True)]
        out["methods"][k]={"MAE_bp":rat(sum(e)/n),"mean_error_bp":rat(sum(s)/n),"MSE_bp_squared":rat(sum(x*x for x in s)/n),
                           "paired_MAE_difference_vs_unconditional_bp":rat(sum(d)/n),"wins_ties_losses_vs_unconditional":
                           [sum(x<0 for x in d),sum(x==0 for x in d),sum(x>0 for x in d)]}
    return out


def delete_year(rows:dict)->dict:
    blocks=[]
    vals={(target,method):[] for target in TARGETS for method in METHODS}
    for y in sorted({m.year for m in rows}):
        kept=[r for m,r in rows.items() if m.year!=y]
        b={"omitted_year":y,"remaining_n":len(kept),"descriptive_support":len(kept)>=MIN_BLOCK}
        if b["descriptive_support"]:
            a={target:stats(kept,target) for target in TARGETS}
            for target,method in vals:
                vals[target,method].append(Fraction(*a[target]["methods"][method]["paired_MAE_difference_vs_unconditional_bp"]))
        blocks.append(b)
    return {"blocks":blocks,"ranges_not_intervals":{"|".join(k):{"min":rat(min(v)),"max":rat(max(v)),
            "negative":sum(x<0 for x in v),"nonnegative":sum(x>=0 for x in v)} if v else None for k,v in vals.items()}}


def window(rows:dict,cpi:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed held-design window")
    status=Counter()
    admitted={}
    for m in bls.months(start,end):
        r,s=estimate(rows,cpi,m)
        status[s]+=1
        if r is not None:
            admitted[m]=r
    support=list(admitted.values())
    return {"start":start.isoformat(),"end":end.isoformat(),"candidate_months":len(bls.months(start,end)),
            "status":dict(status),"all_models_common":len(admitted),
            "prior_n_range":[min(x["training_n"] for x in support),max(x["training_n"] for x in support)] if support else None,
            "current_regime_n_range":[min(x["same_regime_n"] for x in support),max(x["same_regime_n"] for x in support)] if support else None,
            "older_regime_n_range":[min(x["older_regime_n"] for x in support),max(x["older_regime_n"] for x in support)] if support else None,
            "regime_labels":dict(Counter(r["current_regime"] for r in support)),
            "older_regime_labels":dict(Counter(r["older_regime"] for r in support)),
            "same_current_and_placebo_regime_count":sum(r["current_regime"]==r["older_regime"] for r in support),
            "benchmarks":{k:stats(support,k) for k in TARGETS},"year_delete":delete_year(admitted),
            "historical_as_issued_eligible":0}


def receipt_bytes(bls_root:Path,wb_root:Path)->bytes:
    bp,_=bls.load_bls(bls_root)
    wp=wb.load_pilot(wb_root)
    rows,cpi=native_rows(bp,wp.rows)
    result={"schema":"quantai-cpi-regime-negative-control-v1",
            "classification":"actual revised-data held-design retrospective benchmark; not a historical or live forecast",
            "pins":{"BLS":bls.RECEIPT_SHA,"BLS_payload":bls.SOURCE_SHA,"WB":wb.RECEIPT_SHA256,"WB_payload":wb.SOURCE_SHA256,
                    "rights":"BLS government-created content generally free with exceptions; World Bank CC BY4 plus additional/third-party terms; local research only"},
            "method":{"target":"US CPI-U exact adjacent monthly SA primary and NSA sensitivity, rounded bp; missing shutdown months withheld",
                      "training":"36 exact calendar month slots ending t-2, >=24 eligible prior pair rows and >=6 conditional rows in each regime; no searching outside window, no target/t-1 training",
                      "regime":"fixed prior energy group median change sign from native day10 UTC/delay3 clock proxy, exact age choice and all nine current/older commodity support; placebo 12-month older regime sign",
                      "methods":"zero, last CPI t-2, unconditional median, current energy-sign-conditioned median, older-sign-conditioned median; no feature/threshold/lag selection",
                      "comparison":"SA/NSA same target support for all methods; exact paired absolute error vs unconditional median, signed mean/MSE and win/tie/loss; calendar-year delete min12, not statistical intervals",
                      "held_design":"2023-24 and 2025-Nov26 fixed windows under new design; rolling past outcomes allowed only when at least t-2, previously inspected raw and outcomes, not pristine holdout",
                      "vintage":"both files captured Dec2026; retrospective observation label and release-delay proxy, not original BLS/WB availability or live forecast"},
            "coverage":{"native_CPI_change_months":len(cpi),"native_current_and_older_regime_rows":len(rows)},
            "windows":[window(rows,cpi,a,b) for a,b in WINDOWS],
            "claims":{"independent_holdout":False,"as_issued":False,"forecast_advantage":False,"causality":False,
                      "statistical_significance":False,"investment_signal":False,"actual_orders":False,
                      "commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
