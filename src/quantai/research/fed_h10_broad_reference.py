"""Official H.10 nominal broad dollar index: exact source table and global date context."""
from __future__ import annotations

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
from quantai.research import nyfed_funding_reference as nyfed
from quantai.research import treasury_current_coverage as treasury

SOURCE="https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm"
METH="https://www.federalreserve.gov/releases/h10/h10_technical_qa.htm"
RELEASE="https://www.federalreserve.gov/releases/h10/"
REVISION="https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10"
TERMS="https://www.federalreserve.gov/disclaimer.htm"
DATA_SHA="6f835d500ec8d7a08d01c4f4b5a2ae71354c8d15f3eebbacd8106ebbec3abc66"
RECEIPT_SHA="04f93700f0b2334640ca0e6e2435c83946fe5dbf4bd24133eac62c143335c5ba"
TITLE="Nominal Broad Dollar Index - Daily Index"
START,END,RELEASE_DAY=date(2006,1,2),date(2026,12,18),date(2026,12,21)
MONTHS=("JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC")
WINDOWS=((START,date(2010,12,31)),(date(2011,1,1),date(2018,12,31)),
         (date(2019,1,1),date(2021,12,31)),(date(2022,1,1),date(2024,12,31)),(date(2025,1,1),END))
ROW=re.compile(r'\s*<tr>\s*<th id="r1" headers="a1">\s*(\d{1,2}-[A-Z]{3}-\d{2})\s*</th>\s*'
               r'<td headers="a2 a1 r1">\s*(ND|[0-9]+\.[0-9]{4})\s*</td>\s*</tr>')
HEAD=re.compile(r'<table class="pubtables" data-sticky-columns="1" data-sticky-rows="1" '
                r'data-other-sticky-ids="t4_nav,navbar-mobile" title="Nominal Broad Dollar Index - Daily Index\s*">\s*'
                r'<thead>\s*<th scope=col>Date</th>\s*<th scope=col>Rate</th>\s*</thead>')


def read_pin(path:Path,sha:str,cap:int)->bytes:
    _checked_local_path(path,exists=True)
    raw=read_bounded(path,cap)
    if hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("source pin mismatch")
    return raw


def utc(s:str)->datetime:
    d=datetime.fromisoformat(s)
    if d.utcoffset()!=timedelta(0) or d.isoformat()!=s:
        raise ValueError("explicit UTC capture")
    return d


def capture(root:Path)->dict:
    item=json.loads(read_pin(root/"fed-h10-broad-receipt.json",RECEIPT_SHA,4096))
    if (set(item)!={"source","method","request_start_utc","status","bytes","sha256","response_complete_utc","content_type"}
            or item["source"]!=SOURCE or item["method"]!="GET" or item["status"]!=200 or item["bytes"]!=903750
            or item["sha256"]!=DATA_SHA or item["content_type"]!="text/html"):
        raise ValueError("capture receipt identity")
    if utc(item["request_start_utc"])>utc(item["response_complete_utc"]) or utc(item["response_complete_utc"]).date()<=RELEASE_DAY:
        raise ValueError("capture release chronology")
    return item


def day(s:str)->date:
    m=re.fullmatch(r"(\d{1,2})-([A-Z]{3})-(\d{2})",s)
    if not m or m[2] not in MONTHS:
        raise ValueError("date label")
    d=date(2000+int(m[3]),MONTHS.index(m[2])+1,int(m[1]))
    if not START<=d<=END or d.weekday()>=5:
        raise ValueError("date scope")
    return d


def level(s:str)->int|None:
    if s=="ND":
        return None
    if not re.fullmatch(r"[0-9]{1,3}\.[0-9]{4}",s):
        raise ValueError("exact index precision")
    v=Decimal(s)
    if not 0<v<1000:
        raise ValueError("index level bound")
    return int(v*10000)


def axis()->tuple[date,...]:
    return tuple(d for i in range((END-START).days+1) if (d:=START+timedelta(days=i)).weekday()<5)


def parse(raw:bytes)->dict[date,int|None]:
    if not 0<len(raw)<=3_000_000:
        raise ValueError("HTML byte bound")
    text=raw.decode("utf-8-sig")
    if text.count("<!-- BEGIN DATA HERE -->")!=1 or len(re.findall(r"<table\b",text,re.I))!=1:
        raise ValueError("ambiguous source table")
    region=text.split("<!-- BEGIN DATA HERE -->",1)[1]
    prefix=re.match(r'\s*<div class="dates">Release Date: Monday, December 21, 2026\s*</div>\s*'
                    r'<h5 class="tablehead">Nominal Broad Dollar Index - Daily Index\s*</h5>\s*'
                    r'<span class="tableunit">\(Higher levels indicate\s*U\.S\. dollar appreciation\)</span>\s*'
                    r'<div data-table-popout="" class="data-table">\s*',region)
    if prefix is None:
        raise ValueError("exact release/title/unit")
    t=region[prefix.end():]
    head=HEAD.match(t)
    if head is None:
        raise ValueError("table/header schema")
    pos=head.end()
    out={}
    while True:
        m=ROW.match(t,pos)
        if m is None:
            break
        d=day(m[1])
        if d in out or len(out)>=6000:
            raise ValueError("duplicate or excessive row")
        out[d]=level(m[2])
        pos=m.end()
    if not re.match(r"\s*</table>",t[pos:]) or tuple(out)!=axis() or len(out)!=5470:
        raise ValueError("table row grammar, order or expected weekday axis")
    return out


def load(root:Path)->tuple[dict,dict]:
    info=capture(root)
    raw=read_pin(root/"fed-h10-broad.html",DATA_SHA,3_000_000)
    if len(raw)!=info["bytes"]:
        raise ValueError("HTML byte count")
    return parse(raw),info


def rebase(panel:dict)->dict:
    values=[v for d,v in panel.items() if d.year==2006 and d.month==1 and v is not None]
    if len(values)!=22:
        raise ValueError("January 2006 rebase support")
    m=Fraction(sum(values),len(values))
    # Display values rounded to 0.0001 index point; mean must be within a
    # half displayed tick of 100. Not a historical as-issued check.
    if abs(m-100*10000)>Fraction(1,2):
        raise ValueError("current archive rebase not consistent")
    return {"January_2006_labels":len(values),"mean_index_ticks_fraction":[m.numerator,m.denominator],
            "mean_minus_100_index_ticks_fraction":[(m-100*10000).numerator,(m-100*10000).denominator],
            "consistent_with_rebased_monthly_average_at_display_precision":True}


def brief(values:list[int])->dict:
    if not values:
        return {"n":0,"median_index_ticks":None,"minimum_index_ticks":None,"maximum_index_ticks":None}
    m=Fraction(median(values))
    return {"n":len(values),"median_index_ticks":[m.numerator,m.denominator],"minimum_index_ticks":min(values),
            "maximum_index_ticks":max(values)}


def window(panel:dict,usd:dict,nominal:dict,sofr:dict,obfr:dict,start:date,end:date)->dict:
    if start>end:
        raise ValueError("reversed dates")
    labels={d for d in panel if start<=d<=end}
    observed={d for d in labels if panel[d] is not None}
    fx={d for d in labels if d in usd and usd[d].rates.get("USD") is not None}
    treas={d for d in labels if d in nominal and all(nominal[d].get(k) is not None for k in ("2 Yr","10 Yr"))}
    funding={d for d in labels if d in sofr and d in obfr}
    joint=observed&fx&treas
    all_joint=joint&funding
    states=Counter(f"{int(d in observed)}{int(d in fx)}{int(d in treas)}{int(d in funding)}" for d in labels)
    return {"start":start.isoformat(),"end":end.isoformat(),"H10_weekday_labels":len(labels),"H10_numeric_labels":len(observed),
            "H10_explicit_ND":len(labels-observed),"ECB_USD_reference_complete":len(fx),
            "Treasury_2y10y_complete":len(treas),"NYFed_SOFR_OBFR_both":len(funding),
            "H10_ECB_Treasury_exact_date_common":len(joint),"H10_ECB_Treasury_funding_exact_date_common":len(all_joint),
            "presence_partition_H10_ECB_Treasury_funding":dict(states),
            "H10_level_all_numeric":brief([panel[d] for d in observed]),
            "H10_level_three_source_common":brief([panel[d] for d in joint]),
            "H10_level_four_family_common":brief([panel[d] for d in all_joint]),
            "latest_three_source_common":max(joint).isoformat() if joint else None,
            "actual_capture_only_historical_support":0}


def receipt_bytes(h10:Path,old_root:Path,current_root:Path,ecb_root:Path,nyfed_root:Path)->bytes:
    panel,info=load(h10)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    nominal,_,boundary=treasury.combine(old,values)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    fx=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    funding,_=nyfed.load(nyfed_root)
    result={"schema":"quantai-fed-h10-broad-reference-v1","classification":"actual official trade-weighted nominal USD index; local descriptive context",
            "attribution":"Source: Board of Governors of the Federal Reserve System, H.10 nominal Broad Dollar Index",
            "sources":{"index_source":SOURCE,"capture_receipt_sha256":RECEIPT_SHA,"capture":info,
                       "methodology":METH,"release_calendar":RELEASE,"revision_notice":REVISION,"copyright":TERMS,
                       "Treasury_archive_sha256":tsy.RECEIPT_SHA256,"Treasury_current_sha256":treasury.RECEIPT_SHA,
                       "Treasury_boundary":boundary,"ECB_archive_sha256":fx.zip_digest,"ECB_receipt_sha256":fx.receipt_digest,
                       "NYFed_funding_receipt_sha256":nyfed.RECEIPT_SHA,"NYFed_notice":nyfed.NOTICE,"NYFed_terms":nyfed.TERMS,
                       "rights":"FRB generally public domain unless specified; attribution; other source terms conditional; no endorsement or raw redistribution"},
            "protocol":{"series":"JRXWTFB_N.B nominal broad trade-weighted USD index; higher = appreciation; index points * 10000 not currency price",
                        "2019_revision":"Feb4 goods-and-services weighted method replaces goods-only under same mnemonic; Jun24 rebase Jan2006 average100; current historical curve revised not old as-issued",
                        "source_end":"Dec21 2026 H.10 release; last observation Dec18 2026; Dec26 capture; no assumption of daily release",
                        "publication":"weekly Monday 16:15 ET for prior business week, holidays shift; not modeled as first release",
                        "known_revision":"official DDP notice corrections to November2026, Nov30/Dec7 H.10 DDP; latest snapshot only, no prior-vintage comparison",
                        "missing":"explicit ND remains absent, no holiday inference or forward fill",
                        "context":"exact native observation labels; ECB USD/EUR bilateral not equivalent to weighted basket; Treasury par tenor and NYFed funding distinct",
                        "metrics":"counts and nominal index point level distributions on fixed support only, no returns or price/FX prediction"},
            "source_coverage":{"weekday_labels":len(panel),"numeric":sum(v is not None for v in panel.values()),
                               "explicit_ND":sum(v is None for v in panel.values()),"first":min(panel).isoformat(),
                               "last":max(panel).isoformat()},
            "rebase_check":rebase(panel),
            "windows":[window(panel,{r.day:r for r in fx.rows},nominal,funding["SOFR"],funding["OBFR"],a,b) for a,b in WINDOWS],
            "limitations":["latest-capture revised historical series, no as-issued evidence",
                           "no comparable prior archived data to quantify known revision magnitude",
                           "different source-specific market closes, calendars and publication times; same observation date not simultaneous availability",
                           "weighted nominal USD index is not bilateral FX, price return or executable exposure",
                           "NY Fed reference-rate context subject to its terms; no commercial clearance"],
            "claims":{"actual_new_official_data":True,"historical_as_issued_verified":False,"independent_price_validation":False,
                      "forecast_or_edge":False,"investment_signal":False,"actual_orders":False,"commercial_clearance":False,
                      "raw_rows_exported":False}}
    enc=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(enc).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
