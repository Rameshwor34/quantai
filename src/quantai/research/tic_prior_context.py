"""Fixed prior-context partition of revised TIC stock/flow evidence; no prediction."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path
from quantai.research import fed_h10_broad_reference as h10
from quantai.research import tic_treasury_holdings as tic
from quantai.research import treasury_current_coverage as treasury

LAGS=(1,2,3)
PRIMARY=2
LOOKBACK=12
MIN_DAYS=15
WINDOWS=(("2023-02","2024-12"),("2025-01","2026-10"))
CODES=("99996","99990","99991","42609","41408","13005","29998")
LABELS=tuple(f"{a}|{b}" for a in ("below","equal","above") for b in ("negative","flat","positive"))
FIELDS=("stock_change","net_sales","price_valuation","other_residual")


def shift(month:str,n:int)->str:
    d=date.fromisoformat(month+"-01")
    if d.isoformat()[:7]!=month:
        raise ValueError("canonical month")
    y,m=divmod(d.year*12+d.month-1+n,12)
    return f"{y:04}-{m+1:02}"


def monthly(index:dict,nominal:dict)->tuple[dict,dict]:
    i=defaultdict(list)
    t=defaultdict(list)
    labels=Counter()
    for d,v in index.items():
        m=d.isoformat()[:7]
        labels[m]+=1
        if v is not None:
            i[m].append(Fraction(v))
    for d,v in nominal.items():
        a,b=v.get("2 Yr"),v.get("10 Yr")
        if a is not None and b is not None:
            t[d.isoformat()[:7]].append(Fraction(b)-Fraction(a))
    im={m:sum(a)/len(a) for m,a in i.items() if len(a)>=MIN_DAYS and len(a)*4>=labels[m]*3}
    tm={m:sum(a)/len(a) for m,a in t.items() if len(a)>=MIN_DAYS}
    return im,tm


def regime(month:str,lag:int,index:dict,curve:dict)->str|None:
    if type(lag) is not int or lag not in LAGS:
        raise ValueError("fixed lag")
    f=shift(month,-lag)
    history=[shift(f,-k) for k in range(1,LOOKBACK+1)]
    if f not in index or f not in curve or any(x not in index for x in history):
        return None
    threshold=median([index[x] for x in history])
    a="above" if index[f]>threshold else "below" if index[f]<threshold else "equal"
    slope=curve[f]
    b="positive" if slope>0 else "negative" if slope<0 else "flat"
    return f"{a}|{b}"


def outcome(panel:dict,month:str,start:str)->tuple[Fraction,...]|None:
    prev=shift(month,-1)
    if prev<start or prev not in panel or month not in panel:
        return None
    p=panel[prev][0]
    now,net,_,_,valuation,_,_=panel[month]
    if p is None or p<=0 or None in (now,net,valuation):
        return None
    delta=now-p
    other=delta-net-valuation
    return tuple(Fraction(1_000_000*x,p) for x in (delta,net,valuation,other))


def rat(x:Fraction)->list[int]:
    return [x.numerator,x.denominator]


def summary(rows:list[tuple[Fraction,...]])->dict:
    n=len(rows)
    if n==0:
        return {"n":0,"mean_ppm":None,"median_ppm":None,"mean_abs_ppm":None}
    columns=list(zip(*rows,strict=True))
    return {"n":n,"mean_ppm":{k:rat(sum(v)/n) for k,v in zip(FIELDS,columns,strict=True)},
            "median_ppm":{k:rat(median(v)) for k,v in zip(FIELDS,columns,strict=True)},
            "mean_abs_ppm":{k:rat(sum(map(abs,v))/n) for k,v in zip(FIELDS,columns,strict=True)}}


def window(panel:dict,start:str,end:str,index:dict,curve:dict)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    months=[m for m in tic.axis() if start<=m<=end]
    outcomes={m:o for m in months if (o:=outcome(panel,m,start)) is not None}
    states={lag:{m:regime(m,lag,index,curve) for m in outcomes} for lag in LAGS}
    common=[m for m in outcomes if all(states[lag][m] is not None for lag in LAGS)]
    groups={}
    for lag in LAGS:
        groups[str(lag)]={label:{"descriptive_support_at_least_six":sum(states[lag][m]==label for m in common)>=6,
                            **summary([outcomes[m] for m in common if states[lag][m]==label])} for label in LABELS}
    return {"start":start,"end":end,"native_months":len(months),"eligible_adjacent_outcomes":len(outcomes),
            "common_all_lag_outcomes":len(common),"unclassified_by_lag":{str(lag):sum(x is None for x in states[lag].values()) for lag in LAGS},
            "context_label_transitions_vs_primary":{str(lag):sum(states[lag][m]!=states[PRIMARY][m] for m in common) for lag in LAGS},
            "unpartitioned_common":summary([outcomes[m] for m in common]),"fixed_partitions":groups,
            "historical_capture_only_admissible":0}


def receipt_bytes(tic_root:Path,old_root:Path,current_root:Path,h10_root:Path)->bytes:
    panels,_=tic.load(tic_root)
    index,_=h10.load(h10_root)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    nominal,_,_=treasury.combine(old,values)
    im,tm=monthly(index,nominal)
    result={"schema":"quantai-tic-prior-context-v1","classification":"retrospective descriptive partition of previously examined revised sources",
            "pins":{"TIC":tic.RECEIPT_SHA,"TIC_payload":tic.DATA_SHA,"H10":h10.RECEIPT_SHA,"H10_payload":h10.DATA_SHA,
                    "Treasury_archive":tsy.RECEIPT_SHA256,"Treasury_current":treasury.RECEIPT_SHA},
            "method":{"primary_lag_completed_months":PRIMARY,"sensitivity_lag_months":list(LAGS),"fixed_trailing_months":LOOKBACK,
                      "benchmark":"unpartitioned same-support unconditional descriptive summary, not a forecast",
                      "classification":"H10 feature-month mean compared to prior 12 monthly means' median (excluding feature month); monthly mean US 10y minus 2y par-yield sign; ties separate",
                      "admission":"minimum 15 observed native days each month; H10 numeric at least 75% native labels; no missing months, interpolation or forward filling",
                      "outcome":"exact millionths of prior TIC total holdings; separate total stock delta, reported total net sales, long price valuation, and unexplained other residual; not a return",
                      "windows":"post-SLT change fixed Feb2023-Dec2024, Jan2025-Oct2026; adjacent outcome does not cross window",
                      "support":"all lag groups use common eligible outcomes; support under six flagged, no significance or optimal lag selection",
                      "availability":"strictly prior observation-month labels but all files captured in December2026 and subject to revisions; not historical first-release or as-issued data",
                      "rights":"local public official source research only; conditional downstream rights; no raw redistribution"},
            "panels":{c:{"name":panels[c][0],"windows":[window(panels[c][1],a,b,im,tm) for a,b in WINDOWS]} for c in CODES},
            "claims":{"historical_as_issued":False,"out_of_sample":False,"causality":False,"forecast":False,
                      "investment_signal":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
