"""Actual Singapore monetary survey stock accounting and monthly context coverage."""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_current_coverage as treasury

RESOURCE="d_023c0f38584a4b42587ebd74bb773db8"
DATASET="https://data.gov.sg/datasets/"+RESOURCE+"/view"
SOURCE="https://data.gov.sg/api/action/datastore_search?resource_id="+RESOURCE
TERMS="https://data.gov.sg/open-data-licence"
SORA_URL="https://www.mas.gov.sg/-/media/mas/sora/historical-sora-data---jul-2005-to-jul-2020.xlsx"
SORA_SHA="69f9f81d170839880a994bc379fc7adc0964a5712ca8f4e439e96323228bf544"
DATA_SHA="b0806bf870a443bb65c6c9fdfb99819e8742f969e552d2de0a34d9205824c758"
RECEIPT_SHA="08643dc14394e5a32a102ad4a73ab2cfdc14c350d8ca903e846078dbaa9e804e"
NOTICE="Contains information from Monetary Survey (End Of Period), Monthly, accessed 26 December 2026 via Singapore Department of Statistics (source Monetary Authority of Singapore), Singapore Open Data Licence v1.0: "+TERMS
SERIES=("Money Supply - M1","Money Supply - Quasi-Money","Money Supply - M2","Domestic Credit - Total",
        "    Domestic Credit - Government","    Domestic Credit - Private Sector","Government Deposits",
        "Net Foreign Position - Total","    Net Foreign Position - Monetary Authority","    Net Foreign Position - Banks","Other Items")
MONTHS=("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")
START,END=date(2021,7,31),date(2026,10,31)
WINDOWS=((START,date(2022,12,31)),(date(2023,1,31),date(2024,12,31)),(date(2025,1,31),END))


def unique(pairs:list[tuple])->dict:
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k]=v
    return result


def bad_constant(_s:str):
    raise ValueError("nonfinite JSON")


def decode(raw:bytes)->dict:
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=bad_constant)
    if type(obj) is not dict:
        raise ValueError("expected object")
    return obj


def read_pin(path:Path,sha:str,cap:int)->bytes:
    _checked_local_path(path,exists=True)
    raw=read_bounded(path,cap)
    if hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("source digest")
    return raw


def utc(s:str)->datetime:
    d=datetime.fromisoformat(s)
    if d.utcoffset()!=timedelta(0) or d.isoformat()!=s:
        raise ValueError("UTC timestamp required")
    return d


def attempts(failed:Path,source:Path)->tuple[dict,dict]:
    a=decode(read_pin(failed/"mas-sora-receipt.json",SORA_SHA,4096))
    if (set(a)!={"source","method","request_start_utc","status","reason","response_complete_utc"}
            or a["source"]!=SORA_URL or a["method"]!="GET" or a["status"]!="blocked" or a["reason"]!="ValueError"):
        raise ValueError("failed SORA capture identity")
    unadmitted=failed/"mas-sora-history.xlsx"
    if unadmitted.exists() or unadmitted.is_symlink():
        raise ValueError("unadmitted SORA payload")
    b=decode(read_pin(source/"singapore-monetary-survey-receipt.json",RECEIPT_SHA,4096))
    if (set(b)!={"source","method","request_start_utc","status","bytes","sha256","response_complete_utc","content_type"}
            or b["source"]!=SOURCE or b["method"]!="GET" or b["status"]!=200 or b["bytes"]!=17826
            or b["sha256"]!=DATA_SHA or b["content_type"]!="application/json; charset=utf-8"):
        raise ValueError("monetary survey capture identity")
    clocks=[utc(it[k]) for it in (a,b) for k in ("request_start_utc","response_complete_utc")]
    if sorted(clocks)!=clocks:
        raise ValueError("capture chronology")
    return a,b


def end_of_month(d:date)->date:
    return d.replace(day=calendar.monthrange(d.year,d.month)[1])


def axis()->tuple[date,...]:
    out=[]
    d=START
    while d<=END:
        out.append(d)
        d=end_of_month(d+timedelta(days=1))
    return tuple(out)


def field(d:date)->str:
    return f"{d.year}{MONTHS[d.month-1]}"


def stock(v)->int:
    if type(v) is not str or not re.fullmatch(r"-?(?:0|[1-9]\d{0,11})(?:\.\d)?",v):
        raise ValueError("exact published decimal S$ million token")
    return int(Decimal(v)*10)


def parse(raw:bytes)->dict[date,tuple[int,...]]:
    if not raw or len(raw)>300_000:
        raise ValueError("dataset size cap")
    obj=decode(raw)
    if set(obj)!={"success","result"} or obj["success"] is not True or type(obj["result"]) is not dict:
        raise ValueError("API response status")
    result=obj["result"]
    months=axis()
    labels=[field(d) for d in reversed(months)]
    expected_fields=[{"type":"text","id":"DataSeries"},*({"type":"numeric","id":k} for k in labels),{"type":"int4","id":"_id"}]
    start="/api/action/datastore_search?resource_id="+RESOURCE
    if (set(result)!={"resource_id","fields","records","_links","total"} or result["resource_id"]!=RESOURCE
            or type(result["total"]) is not int or result["total"]!=len(SERIES)
            or result["fields"]!=expected_fields or result["_links"]!={"start":start,"next":start+"&offset=100"}
            or type(result["records"]) is not list or len(result["records"])!=result["total"]):
        raise ValueError("exact field/record/coverage schema")
    rows={}
    for item in result["records"]:
        if (type(item) is not dict or set(item)!={"DataSeries","_id",*labels}
                or type(item["_id"]) is not int or not 1<=item["_id"]<=len(SERIES)
                or item["DataSeries"]!=SERIES[item["_id"]-1] or item["_id"] in rows):
            raise ValueError("series identity or duplicate")
        rows[item["_id"]]=tuple(stock(item[k]) for k in labels)
    if set(rows)!=set(range(1,len(SERIES)+1)):
        raise ValueError("missing monetary survey series")
    out={}
    for i,d in enumerate(reversed(months)):
        out[d]=tuple(rows[k][i] for k in range(1,len(SERIES)+1))
    return out


def residuals(v:tuple[int,...])->dict:
    if len(v)!=11 or any(type(x) is not int for x in v):
        raise ValueError("11 stock amounts in 0.1 S$ million ticks required")
    m1,q,m2,dc,g,p,gd,nfp,ma,banks,other=v
    return {"M2_minus_M1_and_quasi":m2-m1-q,"credit_minus_government_and_private":dc-g-p,
            "NFP_minus_MAS_and_banks":nfp-ma-banks,
            "M2_minus_credit_plus_deposits_minus_NFP_and_other":m2-dc+gd-nfp-other}


def reconcile(panel:dict)->dict:
    groups={}
    quarantined=set()
    for d,v in panel.items():
        for key,res in residuals(v).items():
            groups.setdefault(key,Counter())[str(res)]+=1
            # All provider stocks printed to 0.1 S$ million. Independent
            # half-unit rounding on three terms allows 1.5 ticks; on five,
            # 2.5 ticks. Residuals are integers, so bounds 1 and 2.
            bound=2 if key.startswith("M2_minus_credit") else 1
            if abs(res)>bound:
                quarantined.add(d)
    return {"residual_histogram_ticks":{k:dict(v) for k,v in groups.items()},
            "out_of_rounding_bound_months":len(quarantined),
            "all_stock_keys_are_native_and_unrepaired":True}


def previous_month(d:date)->date:
    return d.replace(day=1)-timedelta(days=1)


def month_last(rows:dict)->dict:
    result={}
    for d in sorted(rows):
        result[end_of_month(d)]=(d,rows[d])
    return result


def summary(values:list[int])->dict:
    if not values:
        return {"n":0,"median_ticks":None,"negative":0,"zero":0,"positive":0}
    m=Fraction(median(values))
    return {"n":len(values),"median_ticks":[m.numerator,m.denominator],
            "negative":sum(v<0 for v in values),"zero":sum(v==0 for v in values),"positive":sum(v>0 for v in values)}


def window(panel:dict,treas:dict,fx:dict,start:date,end:date)->dict:
    if start>end:
        raise ValueError("reversed window")
    months={d for d in panel if start<=d<=end}
    t={d for d in months if d in treas and all(treas[d][1].get(k) is not None for k in ("2 Yr","10 Yr"))}
    f={d for d in months if d in fx and ecb.cross_rate(fx[d][1],"USD","SGD") is not None}
    joint=t&f
    # Stocks and context are period-aligned, not known synchronously.
    if any(treas[d][0]>d for d in t) or any(fx[d][0]>d for d in f):
        raise ValueError("future reference date")
    changes=[tuple(a-b for a,b in zip(panel[d],panel[previous_month(d)],strict=True))
             for d in sorted(joint) if previous_month(d) in panel]
    return {"start":start.isoformat(),"end":end.isoformat(),"stock_months":len(months),
            "Treasury_2y10y_same_month_complete":len(t),"ECB_USD_SGD_same_month_complete":len(f),
            "joint_complete":len(joint),"joint_previous_stock_month_present":len(changes),
            "coverage_states_Treasury_ECB":dict(Counter(f"{int(d in t)}{int(d in f)}" for d in months)),
            "Treasury_latest_native_equals_month_end":sum(treas[d][0]==d for d in t),
            "ECB_latest_native_equals_month_end":sum(fx[d][0]==d for d in f),
            "M2_stock_change_ticks_joint":summary([v[2] for v in changes]),
            "domestic_credit_stock_change_ticks_joint":summary([v[3] for v in changes]),
            "net_foreign_position_stock_change_ticks_joint":summary([v[7] for v in changes]),
            "actual_capture_only_historical_support":0}


def receipt_bytes(failed:Path,source:Path,archive:Path,current_root:Path,ecb_root:Path)->bytes:
    a,b=attempts(failed,source)
    raw=read_pin(source/"singapore-monetary-survey.json",DATA_SHA,300_000)
    if len(raw)!=b["bytes"]:
        raise ValueError("source byte count")
    panel=parse(raw)
    rec=reconcile(panel)
    if rec["out_of_rounding_bound_months"]:
        raise ValueError("accounting residual beyond printed precision")
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(archive/name,exists=True)
    old=tsy.load_pinned_sources(archive)
    values,_=treasury.load(current_root)
    nominal,_,boundary=treasury.combine(old,values)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    fx=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    result={"schema":"quantai-singapore-monetary-survey-v1",
            "classification":"actual official monetary balance-sheet stock context; SORA workbook acquisition failed",
            "attribution":NOTICE,"sources":{"failed_SORA_receipt_sha256":SORA_SHA,"failed_SORA_attempt":a,
                "SORA_rows_admitted":0,"data_portal":DATASET,"source_receipt_sha256":RECEIPT_SHA,"dataset_capture":b,
                "licence":TERMS,"dataset_revision":"MAS Notice 610 change from 2021 July; prior series discontinued",
                "Treasury_archive_receipt_sha256":tsy.RECEIPT_SHA256,"Treasury_current_receipt_sha256":treasury.RECEIPT_SHA,
                "Treasury_boundary":boundary,"ECB_archive_sha256":fx.zip_digest,"ECB_receipt_sha256":fx.receipt_digest,
                "rights":"Singapore Open Data Licence with attribution and third-party limitations; other source terms conditional, no raw redistribution"},
            "protocol":{"units":"S$ million end-period stocks, integer ticks of 0.1 S$ million, signed other items allowed",
                        "identity":"published M2=M1+quasi, domestic credit=government+private, NFP=MAS+banks; observed balance identity M2=credit-government deposits+NFP+other",
                        "rounding_bounds":"three independently printed one-decimal terms <=1 integer tick residual, five <=2; never repair",
                        "months":"64 July2021-Oct2026 native period labels; no earlier discontinued data join",
                        "release":"MAS monthly tables typically last working day following reference month; portal metadata updated 30 Nov 2026; historical first vintages not established",
                        "joint":"latest native within-month Treasury and ECB USD/SGD references, no fallback, same month not simultaneous release",
                        "changes":"signed end-period stock differences, not net transactions/flows or causal effects"},
            "survey":{"series_count":len(SERIES),"months":len(panel),"numeric_cells":sum(len(v) for v in panel.values()),
                      "first_period":min(panel).isoformat(),"last_period":max(panel).isoformat(),
                      "negative_cells_by_series":{SERIES[i].strip():sum(v[i]<0 for v in panel.values()) for i in range(len(SERIES))}},
            "reconciliation":rec,"windows":[window(panel,month_last(nominal),month_last({r.day:r for r in fx.rows}),x,y) for x,y in WINDOWS],
            "limitations":["failed SORA means no SGD overnight-rate dataset; monetary survey is a stock dataset, not a rates substitute",
                           "SORA response failed admission without a verified numeric HTTP status; no retry",
                           "aggregate stock changes may reflect valuation/reclassification as well as transactions, not measured flows",
                           "net foreign position is not official reserves; Singapore exchange-rate-focused policy not inferred from M2",
                           "later publication and revisions prevent historical as-issued inference; no price/return/causal forecast"],
            "claims":{"actual_new_official_stock_data":True,"actual_SORA_data":False,"historical_as_issued_verified":False,
                      "fund_flow_measured":False,"forecast_or_edge":False,"investment_signal":False,
                      "actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    enc=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(enc).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
