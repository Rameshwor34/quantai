"""Pinned Treasury TIC native stocks, transactions, valuation and cross-market context."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path
from quantai.research import fed_h10_broad_reference as h10
from quantai.research import treasury_current_coverage as treasury

SOURCE="https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt"
DATA_SHA="1da91a86315d09d9624b88c33c415d963d3b005b1b7bf9f0d202f1f307aa50f9"
RECEIPT_SHA="75223cb93ff98c81987fbf0b31dce48a755fbbc37b4c6e17c7cf6559898bf3a8"
COLS=("country","country_code","date","for_treas_pos","for_treas_net","for_lt_treas_pos","for_lt_treas_net",
      "for_lt_treas_valchg","for_st_treas_pos","for_st_treas_net")
START,END="2020-01","2026-10"
BREAK="2023-02"
RELEASE=date(2026,12,15)
SELECT={"42609":"Japan","41408":"China, Mainland","13005":"United Kingdom","29998":"Canada",
        "99996":"Grand Total","99990":"Of Which: Foreign Official","99991":"Of Which: Foreign Non-Official"}
WINDOWS=(("2020-01","2023-01"),("2023-02","2024-12"),("2025-01","2026-10"))


def axis()->tuple[str,...]:
    return tuple(f"{y:04}-{m:02}" for y in range(2020,2027) for m in range(1,13)
                 if START<=f"{y:04}-{m:02}"<=END)


def integer(s:str,stock:bool)->int|None:
    if s=="n.a.":
        return None
    if not re.fullmatch(r"-?(0|[1-9][0-9]{0,8})",s):
        raise ValueError("native integer millions or explicit n.a.")
    n=int(s)
    if stock and n<0:
        raise ValueError("negative holdings")
    return n


def parse(raw:bytes)->dict:
    if not 0<len(raw)<=1_000_000:
        raise ValueError("byte bound")
    rows=[s.split("\t") for s in raw.decode("utf-8").splitlines()]
    if len(rows)!=7490 or any(len(r)!=10 for r in rows):
        raise ValueError("table extent")
    head=["Table 3: U.S. Treasury Securities Held by Foreign Residents 1/",
          "All Countries and International and Regional Organizations",
          "A positive number for net U.S. sales to foreigners denotes an increase in a foreign position",
          "Millions of dollars","Link: "+SOURCE,""]
    if [r[0] for r in rows[:6]]!=head or any(any(r[1:]) for r in rows[:6]) or tuple(rows[8])!=COLS:
        raise ValueError("table identity and native column schema")
    if rows[6]!=["","","","Total U.S. Treasuries","Total U.S. Treasuries",
                 "Long-term U.S. Treasuries","Long-term U.S. Treasuries","Long-term U.S. Treasuries",
                 "Short-term U.S. Treasuries","Short-term U.S. Treasuries"] or rows[7]!=[
                     "Country","Country Code","Date","Holdings","Net U.S. Sales","Holdings","Net U.S. Sales",
                     "Valuation Change","Holdings","Net U.S. Sales"]:
        raise ValueError("stock/flow column identity")
    if (rows[7472][0]!="Notes:" or any(any(r[1:]) for r in rows[7471:])
            or rows[7476][0]!="2/ Short-term Treasury bill net transactions are estimated as the month-over-month change in position, with zero estimated valuation change."
            or rows[-1][0]!="for_st_treas_net: current minus prior month of for_st_treas_pos"):
        raise ValueError("source footer")
    out={}
    for r in rows[9:7471]:
        name,code,month=r[:3]
        if not name or len(name)>80 or not re.fullmatch(r"[0-9]{5}",code) or month not in axis():
            raise ValueError("country code/month")
        if code not in out:
            out[code]=(name,{})
        existing,panel=out[code]
        if existing!=name or month in panel:
            raise ValueError("country identity or duplicate month")
        panel[month]=tuple(integer(v,i in (0,2,5)) for i,v in enumerate(r[3:]))
    if len(out)!=91 or len({x[0] for x in out.values()})!=91 or any(tuple(p)!=axis()[::-1] for _,p in out.values()):
        raise ValueError("panel coverage, order or unique identities")
    if any(out.get(c,("",None))[0]!=n for c,n in SELECT.items()):
        raise ValueError("selected code identity")
    if any(v[1] is not None or v[3] is not None or v[4] is not None
           for _,p in out.values() for m,v in p.items() if m<BREAK):
        raise ValueError("pre-break unsupported transaction/valuation field")
    return out


def load(root:Path)->tuple[dict,dict]:
    info=json.loads(h10.read_pin(root/"tic-source-receipt.json",RECEIPT_SHA,4096))
    if (set(info)!={"source","method","request_start_utc","status","bytes","sha256","response_complete_utc","content_type"}
            or info["source"]!=SOURCE or info["method"]!="GET" or info["status"]!=200
            or info["bytes"]!=462208 or info["sha256"]!=DATA_SHA or info["content_type"]!="text/plain"):
        raise ValueError("capture identity")
    a,b=(datetime.fromisoformat(info[k]) for k in ("request_start_utc","response_complete_utc"))
    if a.utcoffset()!=timedelta(0) or b.utcoffset()!=timedelta(0) or a>b or b.date()<=RELEASE:
        raise ValueError("capture chronology")
    raw=h10.read_pin(root/"tic-table3.txt",DATA_SHA,1_000_000)
    if len(raw)!=info["bytes"]:
        raise ValueError("byte count")
    return parse(raw),info


def residual(values:list[int])->dict:
    return {"complete":len(values),"exact_zero":sum(v==0 for v in values),
            "within_one_display_million":sum(abs(v)<=1 for v in values),
            "min_USD_millions":min(values) if values else None,"max_USD_millions":max(values) if values else None,
            "absolute_sum_USD_millions":sum(map(abs,values))}


def diagnostics(panel:dict,start:str,end:str)->dict:
    if start>end or start not in axis() or end not in axis():
        raise ValueError("window")
    months=[m for m in axis() if start<=m<=end]
    prev={m:p for p,m in zip(axis(),axis()[1:],strict=False)}
    missing=[0]*7
    stock=[]
    net=[]
    short_identity=[]
    long_other=[]
    total_other=[]
    stock_delta=[]
    for m in months:
        if m not in panel:
            raise ValueError("missing native month")
        t,n,lt,ln,lv,s,sn=panel[m]
        for i,v in enumerate(panel[m]):
            missing[i]+=v is None
        if None not in (t,lt,s):
            stock.append(t-lt-s)
        if None not in (n,ln,sn):
            net.append(n-ln-sn)
        # Adjacent only, and same fixed window. Do not bridge regime or missing prior values.
        if m not in prev or prev[m] not in months:
            continue
        pt,_,pl,_,_,ps,_=panel[prev[m]]
        if None not in (s,ps,sn):
            short_identity.append(s-ps-sn)
        if None not in (lt,pl,ln,lv):
            long_other.append(lt-pl-ln-lv)
        if None not in (t,pt,n,lv):
            total_other.append(t-pt-n-lv)
        if None not in (t,pt):
            stock_delta.append(t-pt)
    return {"native_months":len(months),"missing_by_native_field":dict(zip(COLS[3:],missing,strict=True)),
            "stock_total_minus_lt_st":residual(stock),"net_total_minus_lt_st":residual(net),
            "short_delta_minus_estimated_flow":residual(short_identity),
            "long_delta_minus_net_and_valuation_unexplained":residual(long_other),
            "total_delta_minus_net_and_lt_valuation_unexplained":residual(total_other),
            "stock_delta_not_flow":residual(stock_delta)}


def context(panel:dict,nominal:dict,fx:dict,index:dict)->dict:
    # One last valid native day per family independently; common date separately.
    result=[]
    for start,end in WINDOWS:
        counts=Counter()
        for m in axis():
            if not start<=m<=end:
                continue
            counts["TIC_native_month"]+=1
            if panel[m][0] is None:
                continue
            counts["TIC_stock_numeric"]+=1
            t={d for d,v in nominal.items() if d.isoformat()[:7]==m and all(v.get(k) is not None for k in ("2 Yr","10 Yr"))}
            f={d for d,v in fx.items() if d.isoformat()[:7]==m and v.rates.get("USD") is not None}
            h={d for d,v in index.items() if d.isoformat()[:7]==m and v is not None}
            if t and f and h:
                counts["all_native_month_context"]+=1
                counts["last_native_dates_equal"]+=max(t)==max(f)==max(h)
                counts["any_exact_shared_market_date"]+=bool(t&f&h)
        result.append({"start":start,"end":end,**dict(counts),"actual_historical_as_issued_support":0})
    return result


def receipt_bytes(tic:Path,old_root:Path,current_root:Path,ecb_root:Path,h10_root:Path)->bytes:
    panels,info=load(tic)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    nominal,_,_=treasury.combine(old,values)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    fx=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    index,_=h10.load(h10_root)
    selected={c:{"name":n,"windows":[{"start":a,"end":b,**diagnostics(panels[c][1],a,b)} for a,b in WINDOWS]}
              for c,n in SELECT.items()}
    all_missing=Counter()
    for _,p in panels.values():
        for v in p.values():
            for k,x in zip(COLS[3:],v,strict=True):
                all_missing[k]+=x is None
    result={"schema":"quantai-tic-treasury-holdings-v1",
            "classification":"actual official local cross-border holdings context; latest revised snapshot",
            "source":{"capture":info,"capture_receipt_sha256":RECEIPT_SHA,"Treasury_archive":tsy.RECEIPT_SHA256,
                      "Treasury_current":treasury.RECEIPT_SHA,"ECB_archive":fx.zip_digest,"ECB_capture":fx.receipt_digest,
                      "H10_capture":h10.RECEIPT_SHA,"rights":"public no-key data; Treasury disclaimer no non-infringement warranty; no commercial clearance or raw redistribution"},
            "coverage":{"native_code_panels":len(panels),"native_months_each":len(axis()),"rows":sum(len(p) for _,p in panels.values()),
                        "first":START,"last":END,"missing_by_native_field":dict(all_missing)},
            "method":{"unit":"integer displayed USD millions; not a price, return, or flow unless native flow column",
                      "release":"October2026 observation released December15 2026, next November release January19 2027; archive captured December26",
                      "revision":"new expanded SLT transaction series February2023; LT valuation since February2023 first published April2024; revised historical archive",
                      "stock":"TIC custody geography not beneficial ownership; short flow estimated stock delta, no estimated valuation",
                      "residual":"stock delta minus net sales minus published LT price valuation; unexplained other changes and rounding, never inferred flows",
                      "context":"same-month labels, separate native date equality; no forward fills, trade timing or contemporaneous historical availability"},
            "selected":selected,"grand_total_context":context(panels["99996"][1],nominal,{r.day:r for r in fx.rows},index),
            "claims":{"historical_as_issued_verified":False,"beneficial_ownership_verified":False,"causality":False,
                      "forecast_or_edge":False,"orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    enc=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(enc).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
