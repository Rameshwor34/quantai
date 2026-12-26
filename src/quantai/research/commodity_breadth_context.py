"""Actual Pink Sheet commodity breadth and strictly prior H10 observation context."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import worldbank_commodity as wb
from quantai.research import fed_h10_broad_reference as h10

GROUPS={"energy":("brent","gas_us","coal_au"),"agriculture":("maize","cocoa","soybeans"),
        "metals":("copper","aluminum","gold")}
SERIES=tuple(c for group in GROUPS.values() for c in group)
WINDOWS=((date(2007,1,1),date(2018,12,1)),(date(2019,1,1),date(2021,12,1)),(date(2022,1,1),date(2026,11,1)))
LAGS=(1,2,3)
PRIMARY=2
FAILURES={
    "FAO":("fao-food-price-private","fao-food-source-receipt.json","f865b2dbab6c036bf545f60c6235bc044013ddaef6c7f8bff6d88e022a253383",403,"HTTPError"),
    "Eurostat":("eurostat-industrial-private","eurostat-industrial-source-receipt.json","d30fddd0b5f8be0150a381caa0d9c6fa8306a0640ecc78df30d444e166d0303e",None,"URLError"),
    "ONS":("ons-industrial-private","ons-industrial-source-receipt.json","19954e4f5c0313dd7a84ec77ba20d316c1ec57172cdf76fd9e2d71926fea686d",403,"HTTPError")}
STATES=("negative","zero","positive")


def shift(m:date,n:int)->date:
    if m.day!=1:
        raise ValueError("month start")
    y,k=divmod(m.year*12+m.month-1+n,12)
    return date(y,k+1,1)


def sign(v)->str:
    return "positive" if v>0 else "negative" if v<0 else "zero"


def changes(panel:dict,m:date)->tuple[dict|None,dict]:
    prev=shift(m,-1)
    prices={}
    states={}
    for c in SERIES:
        a=panel.get(prev,{}).get(c)
        b=panel.get(m,{}).get(c)
        if m in wb.SPECS[c].known_breaks:
            states[c]="known_source_definition_break"
        elif a is None or b is None:
            states[c]="missing_pair"
        elif a<=0 or b<=0:
            states[c]="nonpositive_pair"
        else:
            prices[c]=round(10_000*(Fraction(b)/Fraction(a)-1))
            states[c]="admitted"
    return (prices if len(prices)==len(SERIES) else None),states


def monthly_index(index:dict)->dict:
    values=defaultdict(list)
    labels=Counter()
    for d,v in index.items():
        m=d.replace(day=1)
        labels[m]+=1
        if v is not None:
            values[m].append(Fraction(v))
    return {m:sum(v)/len(v) for m,v in values.items() if len(v)>=15 and len(v)*4>=labels[m]*3}


def state(index:dict,m:date,lag:int)->str|None:
    if type(lag) is not int or lag not in LAGS:
        raise ValueError("fixed lag")
    f=shift(m,-lag)
    p=shift(f,-1)
    if f not in index or p not in index:
        return None
    return sign(index[f]-index[p])


def row_metrics(values:dict)->dict:
    if set(values)!=set(SERIES) or any(type(v) is not int for v in values.values()):
        raise ValueError("complete fixed nine integer bp series")
    med={k:median([values[s] for s in names]) for k,names in GROUPS.items()}
    spread={k:Fraction(sum(abs(values[s]-med[k]) for s in names),len(names)) for k,names in GROUPS.items()}
    return {"group_median":med,"dispersion":spread,"positive":sum(v>0 for v in values.values()),
            "negative":sum(v<0 for v in values.values()),"zero":sum(v==0 for v in values.values()),
            "all_group_positive":all(v>0 for v in med.values()),"all_group_negative":all(v<0 for v in med.values()),
            "mixed_group_directions":any(v<0 for v in med.values()) and any(v>0 for v in med.values())}


def rat(v:Fraction)->list[int]:
    return [v.numerator,v.denominator]


def stats(items:list[dict])->dict:
    n=len(items)
    if not n:
        return {"n":0,"mean_category_median_bp":None,"mean_category_abs_dispersion_bp":None}
    return {"n":n,"positive_commodity_cells":sum(v["positive"] for v in items),
            "negative_commodity_cells":sum(v["negative"] for v in items),"zero_commodity_cells":sum(v["zero"] for v in items),
            "all_group_positive_months":sum(v["all_group_positive"] for v in items),
            "all_group_negative_months":sum(v["all_group_negative"] for v in items),
            "mixed_positive_negative_group_months":sum(v["mixed_group_directions"] for v in items),
            "mean_category_median_bp":{g:rat(Fraction(sum(v["group_median"][g] for v in items),n)) for g in GROUPS},
            "mean_category_abs_dispersion_bp":{g:rat(sum(v["dispersion"][g] for v in items)/n) for g in GROUPS}}


def window(panel:dict,index:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    m=start
    count=0
    status=Counter()
    per={}
    while m<=end:
        count+=1
        values,s=changes(panel,m)
        for c,v in s.items():
            status[f"{c}|{v}"]+=1
        if values is not None:
            per[m]=row_metrics(values)
        m=shift(m,1)
    labels={lag:{m:state(index,m,lag) for m in per} for lag in LAGS}
    common=[m for m in per if all(group[m] is not None for group in labels.values())]
    result={"start":start.isoformat(),"end":end.isoformat(),"candidate_months":count,"commodity_complete":len(per),
            "all_lag_common":len(common),"commodity_pair_status":dict(status),"unpartitioned_common":stats([per[m] for m in common]),
            "lag_change_count_vs_primary":{str(lag):sum(labels[lag][m]!=labels[PRIMARY][m] for m in common) for lag in LAGS},
            "fixed_lag_partitions":{},"historical_as_issued_eligible":0}
    for lag in LAGS:
        result["fixed_lag_partitions"][str(lag)]={s:stats([per[m] for m in common if labels[lag][m]==s]) for s in STATES}
    return result


def failure_evidence(root:Path)->dict:
    out={}
    for name,(folder,file,sha,status,error) in FAILURES.items():
        item=json.loads(h10.read_pin(root/folder/file,sha,4096))
        if (set(item)!={"source","method","request_start_utc","error","status","response_complete_utc"}
                or item["method"]!="GET" or item["status"]!=status or item["error"]!=error
                or h10.utc(item["request_start_utc"])>h10.utc(item["response_complete_utc"])):
            raise ValueError("failed acquisition identity")
        out[name]={"receipt_sha256":sha,"capture":item,"payload_admitted":False}
    return out


def receipt_bytes(failure_root:Path,wb_root:Path,h10_root:Path)->bytes:
    failure=failure_evidence(failure_root)
    pilot=wb.load_pilot(wb_root)
    idx,_=h10.load(h10_root)
    index=monthly_index(idx)
    result={"schema":"quantai-commodity-breadth-context-v1","classification":"actual existing-source retrospective descriptive breadth; new acquisition attempts failed",
            "failed_new_sources":failure,"pins":{"WorldBank_archive":wb.SOURCE_SHA256,"WorldBank_receipt":wb.RECEIPT_SHA256,
            "H10_archive":h10.DATA_SHA,"H10_receipt":h10.RECEIPT_SHA},
            "method":{"fixed_groups":GROUPS,"units":"within-series simple percentage change of monthly reference averages rounded to bp, no pooled raw levels or tradable returns",
                      "admission":"positive complete adjacent months all nine series, exclude known source-definition break month, no interpolation",
                      "category":"median of three changes in each fixed group and mean absolute distance to category median; no market/economic weights",
                      "H10":"monthly arithmetic mean of numeric daily index levels >=15 and >=75% provider weekday labels; sign of prior relative month mean change at lag2, lag1/3 sensitivity",
                      "support":"fixed 2007-18,2019-21,2022-Nov26; common all lags, unpartitioned same support; no lag/model selection",
                      "vintage":"latest revised captures only, prior observation labels not as-issued; zero historical capture-only eligibility",
                      "rights":"World Bank conditional source-specific terms and attribution, Federal Reserve general public-domain exceptions; local research only/no redistribution"},
            "windows":[window(pilot.rows,index,a,b) for a,b in WINDOWS],
            "claims":{"new_actual_source_acquired":False,"historical_as_issued":False,"forecast":False,
                      "causality":False,"investment_signal":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
