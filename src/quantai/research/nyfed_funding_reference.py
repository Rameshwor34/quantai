"""Pinned actual NY Fed SOFR/OBFR reference-rate data, local descriptive research."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from statistics import median

from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_current_coverage as treasury

SOFR="https://www.newyorkfed.org/markets/reference-rates/sofr/"
OBFR="https://www.newyorkfed.org/markets/reference-rates/obfr"
METHOD="https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates"
TERMS="https://www.newyorkfed.org/privacy/termsofuse"
API="https://markets.newyorkfed.org/static/docs/markets-api.html"
NOTICE=("SOFR and OBFR data are subject to the Terms of Use at newyorkfed.org. "
        "The New York Fed bears no responsibility for QuantAI's publication of these data, "
        "does not sanction or endorse republication, and assumes no liability for your use.")
PINS={"SOFR":("secured","8e87c37cb9cfb8fb119baa3c8ca9dae5d473102a7d7b4b29f3b98c2222eaeb6f",422500,1992),
      "OBFR":("unsecured","01b82061470e0d53db30d5a6a6a4d28afc055e3bc068e71b9067ace2c4472341",424672,2003)}
RECEIPT_SHA="a48999afc9df269fde3f04a3fe1c3040ec1bd4fd4d6f4feacb5cf4eb06aeee70"
START,END=date(2019,1,1),date(2026,12,24)
WINDOWS=((START,date(2021,12,31)),(date(2022,1,1),date(2024,12,31)),(date(2025,1,1),END))
PERCENTILES=tuple(f"percentPercentile{i}" for i in (1,25,75,99))
FIELDS={"effectiveDate","type","percentRate","revisionIndicator",*PERCENTILES}


def source_url(name:str)->str:
    kind=PINS[name][0]
    return f"https://markets.newyorkfed.org/api/rates/{kind}/{name.lower()}/search.json?startDate=2019-01-01&endDate=2026-12-24&type=rate"


def unique(pairs:list[tuple])->dict:
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k]=v
    return d


def bad_constant(_text:str):
    raise ValueError("nonfinite numeric constant")


def decode(raw:bytes):
    return json.loads(raw,object_pairs_hook=unique,parse_float=Decimal,parse_constant=bad_constant)


def read_pin(path:Path,digest:str,cap:int)->bytes:
    _checked_local_path(path,exists=True)
    raw=read_bounded(path,cap)
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("source pin mismatch")
    return raw


def utc(s:str)->datetime:
    dt=datetime.fromisoformat(s)
    if dt.utcoffset()!=timedelta(0) or dt.isoformat()!=s:
        raise ValueError("canonical UTC capture required")
    return dt


def receipt(root:Path)->dict:
    rows=decode(read_pin(root/"nyfed-funding-receipt.json",RECEIPT_SHA,4096))
    if not isinstance(rows,list) or len(rows)!=2:
        raise ValueError("exact SOFR and OBFR capture receipt")
    fields={"source","series","method","request_start_utc","response_complete_utc","status","bytes","sha256","content_type"}
    out={}
    last=None
    for item,name in zip(rows,PINS,strict=True):
        _,sha,n,_=PINS[name]
        if (set(item)!=fields or item["source"]!=source_url(name) or item["series"]!=name.lower()
                or item["method"]!="GET" or item["status"]!=200 or type(item["bytes"]) is not int
                or item["bytes"]!=n or item["sha256"]!=sha or item["content_type"]!="application/json;charset=utf-8"):
            raise ValueError("capture receipt mismatch")
        a,b=(utc(item[k]) for k in ("request_start_utc","response_complete_utc"))
        if a>b or (last is not None and a<last):
            raise ValueError("capture chronology")
        out[name]=item
        last=b
    return out


@dataclass(frozen=True)
class Rate:
    day:date
    bp:int
    percentiles:tuple[int,...]|None
    revision:bool
    footnote:int|None


def bp(v)->int:
    if type(v) not in {int,Decimal}:
        raise ValueError("numeric annual percentage rate required")
    d=Decimal(v)
    if not d.is_finite() or abs(d)>100 or d*100!=(d*100).to_integral_value():
        raise ValueError("rate precision/bound")
    return int(d*100)


def row(item:dict,name:str)->Rate:
    if type(item) is not dict or set(item) not in (FIELDS,FIELDS|{"footnoteId"}):
        raise ValueError("exact API row schema")
    if item["type"]!=name or name not in PINS:
        raise ValueError("wrong reference rate series")
    label=item["effectiveDate"]
    d=date.fromisoformat(label)
    if d.isoformat()!=label or not START<=d<=END or d.weekday()>=5:
        raise ValueError("invalid effective date")
    level=bp(item["percentRate"])
    raw=[item[k] for k in PERCENTILES]
    foot=item.get("footnoteId")
    if "footnoteId" in item and (type(foot) is not int or foot not in {1,2}):
        raise ValueError("unexpected footnote identity")
    if name=="SOFR" and foot not in {None,2} or name=="OBFR" and foot not in {None,1}:
        raise ValueError("unregistered per-series footnote")
    rev=item["revisionIndicator"]
    if type(rev) is not str or rev not in {"","r"}:
        raise ValueError("revision flag")
    if all(v=="NA" for v in raw):
        if name!="SOFR" or foot!=2:
            raise ValueError("unregistered missing-percentile state")
        pct=None
    else:
        pct=tuple(bp(v) for v in raw)
        if not pct[0]<=pct[1]<=level<=pct[2]<=pct[3]:
            raise ValueError("percentile/median order")
        if name=="SOFR" and foot==2:
            raise ValueError("footnote/missingness mismatch")
    return Rate(d,level,pct,rev=="r",foot)


def parse(raw:bytes,name:str,expected_n:int,captured:datetime)->dict[date,Rate]:
    if not raw or len(raw)>1_000_000 or captured.utcoffset()!=timedelta(0):
        raise ValueError("payload bound or capture clock")
    obj=decode(raw)
    if type(obj) is not dict or set(obj)!={"refRates"} or type(obj["refRates"]) is not list or not expected_n==len(obj["refRates"])<=3000:
        raise ValueError("exact rate object and count")
    result={}
    prev=None
    for item in obj["refRates"]:
        r=row(item,name)
        if r.day>=captured.date() or (prev is not None and r.day>=prev):
            raise ValueError("not strictly descending unique effective dates before capture")
        result[r.day]=r
        prev=r.day
    if not result:
        raise ValueError("empty reference series")
    return result


def load(root:Path)->tuple[dict,dict]:
    entries=receipt(root)
    panels={}
    for name,(_,sha,n,count) in PINS.items():
        raw=read_pin(root/f"nyfed-{name.lower()}.json",sha,1_000_000)
        if len(raw)!=n:
            raise ValueError("source byte count differs")
        panels[name]=parse(raw,name,count,utc(entries[name]["response_complete_utc"]))
    return panels,entries


def brief(values:list[int])->dict:
    if not values:
        return {"n":0,"median_bp":None,"min_bp":None,"max_bp":None,"negative":0,"zero":0,"positive":0}
    mid=Fraction(median(values))
    return {"n":len(values),"median_bp":[mid.numerator,mid.denominator],"min_bp":min(values),"max_bp":max(values),
            "negative":sum(v<0 for v in values),"zero":sum(v==0 for v in values),"positive":sum(v>0 for v in values)}


def clean(r:Rate)->bool:
    return not r.revision and r.footnote is None and r.percentiles is not None


def fixed_window(sofr:dict,obfr:dict,bill:dict,fx:dict,start:date,end:date)->dict:
    if start>end:
        raise ValueError("reversed interval")
    s,o,t,f=({d for d in x if start<=d<=end} for x in (sofr,obfr,bill,fx))
    both=s&o
    clean_both={d for d in both if clean(sofr[d]) and clean(obfr[d])}
    eligible_t={d for d in t if bill[d].get("13 WEEKS COUPON EQUIVALENT") is not None}
    eligible_fx={d for d in f if fx[d].rates.get("USD") is not None}
    joint=both&eligible_t&eligible_fx
    clean_joint=joint&clean_both
    union=s|o|t|f
    states=Counter(f"{int(d in s)}{int(d in o)}{int(d in eligible_t)}{int(d in eligible_fx)}" for d in union)
    def spread(v:set[date])->dict:
        return brief([sofr[d].bp-obfr[d].bp for d in sorted(v)])
    def bill_basis(v:set[date])->dict:
        return brief([sofr[d].bp-bp(bill[d]["13 WEEKS COUPON EQUIVALENT"]) for d in sorted(v)])
    def pct_width(series:dict,dates:set)->dict:
        return brief([series[d].percentiles[2]-series[d].percentiles[1] for d in dates if series[d].percentiles is not None])
    return {"start":start.isoformat(),"end":end.isoformat(),"SOFR_labels":len(s),"OBFR_labels":len(o),
            "Treasury_bill_labels":len(t),"Treasury_13week_coupon_complete":len(eligible_t),
            "ECB_labels":len(f),"ECB_USD_reference_complete":len(eligible_fx),"union":len(union),
            "joint_complete_partition_SOFR_OBFR_Treasury_ECB":dict(states),
            "both_funding_dates":len(both),"both_funding_clean_dates":len(clean_both),
            "joint_funding_bill_FX_dates":len(joint),"joint_clean_dates":len(clean_joint),
            "latest_joint_effective_label":max(joint).isoformat() if joint else None,
            "SOFR_minus_OBFR_bp_all_common":spread(both),"SOFR_minus_OBFR_bp_clean_common":spread(clean_both),
            "SOFR_minus_OBFR_bp_all_joint":spread(joint),"SOFR_minus_OBFR_bp_clean_joint":spread(clean_joint),
            "SOFR_minus_Treasury_13week_coupon_bp_joint":bill_basis(joint),
            "SOFR_IQR_bp_available":pct_width(sofr,s),"OBFR_IQR_bp_available":pct_width(obfr,o),
            "actual_capture_only_historical_support":0}


def overview(series:dict)->dict:
    return {"labels":len(series),"first_label":min(series).isoformat(),"last_label":max(series).isoformat(),
            "footnote_ids":dict(Counter(str(v.footnote) for v in series.values() if v.footnote is not None)),
            "revision_flags":sum(v.revision for v in series.values()),
            "missing_percentile_rows":sum(v.percentiles is None for v in series.values()),
            "clean_rows":sum(clean(v) for v in series.values()),
            "annual_rate_bp_summary":brief([v.bp for v in series.values()])}


def receipt_bytes(nyfed_root:Path,old_root:Path,current_root:Path,ecb_root:Path)->bytes:
    funding,entries=load(nyfed_root)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    _,bill,boundary=treasury.combine(old,values)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    ref=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    fx={r.day:r for r in ref.rows}
    result={"schema":"quantai-nyfed-funding-reference-v1","classification":"actual official funding-reference coverage; research-only",
            "notice":NOTICE,"sources":{"NYFed_receipt_sha256":RECEIPT_SHA,"NYFed_capture_entries":entries,"API":API,
                                       "SOFR":SOFR,"OBFR":OBFR,"methodology":METHOD,"terms":TERMS,
                                       "Treasury_archive_sha256":tsy.RECEIPT_SHA256,"Treasury_current_sha256":treasury.RECEIPT_SHA,
                                       "Treasury_boundary":boundary,"ECB_archive_sha256":ref.zip_digest,"ECB_receipt_sha256":ref.receipt_digest,
                                       "rights":"conditional local research; NY Fed terms, DTCC underlying license, no endorsement or redistribution"},
            "protocol":{"SOFR":"USD secured overnight Treasury repo volume-weighted median reference",
                        "OBFR":"USD unsecured overnight bank funding including Eurodollar transactions",
                        "units":"percent per annum to integer basis points; percentiles basis points, no volume requested",
                        "date":"effective transaction date not publication time; typically next business day ~08:00 ET SOFR/~09:00 ET OBFR",
                        "revisions":"observed API revision flags and footnote IDs preserved without claiming full vintage history",
                        "footnote_IDs":"numeric IDs retained, no unverified mapping; SOFR ID2 all percentile NA; no imputation",
                        "clean_subset":"both rates no revision flag, no footnote, all percentiles present; not proof of no revisions",
                        "joint":"exact native dates including Treasury 13-week coupon equivalent annual yield and ECB USD per EUR reference; no fill or clock synchronization",
                        "spread":"descriptive basis-point quote differences; secured vs unsecured participant/market scope; bill tenor differs; not returns or executable financing"},
            "source_overviews":{k:overview(v) for k,v in funding.items()},
            "windows":[fixed_window(funding["SOFR"],funding["OBFR"],bill,fx,a,b) for a,b in WINDOWS],
            "limitations":["SOFR and OBFR captured on 2026-12-26 after all registered effective dates; historical first releases not verified",
                           "publication normally next business day, possible 14:30 ET revisions and later summary-stat updates",
                           "nonmatching effective date labels are not necessarily omissions or holidays; no fabricated observations",
                           "Treasury 13-week coupon-equivalent quotation is not overnight financing; ECB currency reference not executable",
                           "no inference of credit spread, collateral-specific rate, global market completeness, risk-free realized returns, forecast or trade"],
            "claims":{"actual_new_official_data":True,"historical_as_issued_verified":False,"independent_price_validation":False,
                      "forecast_or_edge":False,"investment_signal":False,"actual_orders":False,"commercial_clearance":False,
                      "raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
