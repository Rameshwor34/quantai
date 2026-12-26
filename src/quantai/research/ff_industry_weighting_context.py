"""Pinned 49 US industry portfolios: weighting sensitivity and private BTC context."""
from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import zipfile
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.research import btc_regional_factor_attribution as btc
from quantai.research import fed_h10_broad_reference as pins

SOURCE="https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/ftp/49_Industry_Portfolios_CSV.zip"
SHA="13935b0f6e099f8c37561e111a9c4c4e8658b9be53e52db540f96ff3c8c1522e"
RECEIPT_SHA="63cf677e38b776f9ffa8f8e6f7dd412d8a8a9e6530cd6ce344378b5c77443e9c"
SIZE=490180
MEMBER_SIZE=2266301
COLUMNS=tuple("Agric Food Soda Beer Smoke Toys Fun Books Hshld Clths Hlth MedEq Drugs Chems Rubbr Txtls BldMt Cnstr Steel FabPr Mach ElcEq Autos Aero Ships Guns Gold Mines Coal Oil Util Telcm PerSv BusSv Hardw Softw Chips LabEq Paper Boxes Trans Whlsl Rtail Meals Banks Insur RlEst Fin Other".split())
SELECT=("Hardw","Softw","Chips","Util","Oil","Banks")
SECTIONS=(("vw_month","Average Value Weighted Returns -- Monthly",1204,"month","return"),
          ("ew_month","Average Equal Weighted Returns -- Monthly",1204,"month","return"),
          ("vw_annual","Average Value Weighted Returns -- Annual",99,"year","return"),
          ("ew_annual","Average Equal Weighted Returns -- Annual",99,"year","return"),
          ("firms","Number of Firms in Portfolios",1204,"month","count"),
          ("size","Average Firm Size",1204,"month","other"),
          ("be_me_total","Sum of BE / Sum of ME",101,"year_extra","other"),
          ("be_me_vw","Value-Weighted Average of BE/ME",101,"year_extra","other"))
WINDOWS=((date(1990,1,1),date(1999,12,1)),(date(2000,1,1),date(2009,12,1)),
         (date(2010,1,1),date(2019,12,1)),(date(2020,1,1),date(2026,10,1)))


def axis(kind:str)->tuple:
    if kind=="month":
        return tuple(btc.shift(date(1926,7,1),i) for i in range(1204))
    if kind=="year":
        return tuple(range(1927,2026))
    if kind=="year_extra":
        return tuple(range(1926,2027))
    raise ValueError("section axis")


def number(s:str,kind:str)->int|None:
    s=s.strip()
    if kind=="count":
        if not re.fullmatch(r"[0-9]{1,4}",s):
            raise ValueError("firm count")
        return int(s)
    if s in ("-99.99","-999","-999.00"):
        return None
    if not re.fullmatch(r"-?[0-9]{1,6}\.[0-9]{2}",s):
        raise ValueError("display decimal")
    v=Decimal(s)
    if kind=="return" and not -100<=v<=1000:
        raise ValueError("return bound")
    if kind=="other" and not -1000<=v<=1_000_000:
        raise ValueError("other bound")
    return int(v*100)


def label(s:str,kind:str):
    s=s.strip()
    if kind=="month":
        if not re.fullmatch(r"[0-9]{6}",s):
            raise ValueError("month label")
        return date(int(s[:4]),int(s[4:]),1)
    if not re.fullmatch(r"[0-9]{4}",s):
        raise ValueError("year label")
    return int(s)


def parse(raw:bytes)->dict:
    if not 0<len(raw)<=3_000_000:
        raise ValueError("member bound")
    ls=raw.decode("ascii").splitlines()
    expected=["This file was created using the 202610 CRSP database.",
              "It contains value- and equal-weighted returns for 49 industry portfolios.","",
              "The portfolios are constructed at the end of June.","","The annual returns are from January to December.",
              "","Missing data are indicated by -99.99 or -999.","",""]
    if ls[:10]!=expected or ls[-1]!="Copyright 2026 Eugene F. Fama and Kenneth R. French" or len(ls)!=5258:
        raise ValueError("native preamble/footer")
    pos=10
    result={}
    for key,title,n,kind,value_kind in SECTIONS:
        if ls[pos].strip()!=title or tuple(x.strip() for x in ls[pos+1].split(","))!=("",*COLUMNS):
            raise ValueError("section title or industry header")
        panel={}
        pos+=2
        for line in ls[pos:pos+n]:
            row=line.split(",")
            if len(row)!=50:
                raise ValueError("section row width")
            d=label(row[0],kind)
            if d in panel:
                raise ValueError("duplicate date")
            panel[d]=dict(zip(COLUMNS,(number(x,value_kind) for x in row[1:]),strict=True))
        if tuple(panel)!=axis(kind):
            raise ValueError("native section axis")
        result[key]=panel
        pos+=n
        if any(x.strip() for x in ls[pos:pos+2]) and key!="be_me_vw":
            raise ValueError("section separation")
        pos+=2
    if pos!=len(ls):
        raise ValueError("unexpected tail")
    return result


def load(root:Path)->tuple[dict,dict]:
    info=json.loads(pins.read_pin(root/"ff-industry-source-receipt.json",RECEIPT_SHA,4096))
    if (set(info)!={"source","method","request_start_utc","status","bytes","sha256","response_complete_utc","content_type"}
            or info["source"]!=SOURCE or info["method"]!="GET" or info["status"]!=200 or info["bytes"]!=SIZE
            or info["sha256"]!=SHA or info["content_type"]!="application/x-zip-compressed"):
        raise ValueError("capture identity")
    if pins.utc(info["request_start_utc"])>pins.utc(info["response_complete_utc"]):
        raise ValueError("capture chronology")
    raw=pins.read_pin(root/"49_Industry_Portfolios_CSV.zip",SHA,2_000_000)
    if len(raw)!=SIZE:
        raise ValueError("zip bytes")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=z.infolist()
        if len(files)!=1:
            raise ValueError("one member")
        f=files[0]
        if (f.filename!="49_Industry_Portfolios.csv" or f.orig_filename!=f.filename or f.is_dir()
                or f.file_size!=MEMBER_SIZE or f.compress_size!=489994 or f.flag_bits&1
                or stat.S_ISLNK(f.external_attr>>16) or f.compress_type!=zipfile.ZIP_DEFLATED):
            raise ValueError("member identity")
        with z.open(f) as stream:
            member=stream.read(MEMBER_SIZE+1)
        if len(member)!=MEMBER_SIZE:
            raise ValueError("expanded bytes")
    return parse(member),info


def rat(n:int,d:int)->list[int]|None:
    if not d:
        return None
    x=Fraction(n,d)
    return [x.numerator,x.denominator]


def row(panel:dict,m:date,c:str)->tuple[int,int,int]|None:
    a,b,n=(panel[k][m][c] for k in ("vw_month","ew_month","firms"))
    if a is None or b is None or n is None or n<=0:
        return None
    return a,b,n


def weight_stats(items:list[tuple[int,int,int]])->dict:
    n=len(items)
    diff=[b-a for a,b,_ in items]
    sign=lambda v: (v>0)-(v<0)  # noqa: E731
    return {"n":n,"firm_count_min":min((f for _,_,f in items),default=None),
            "firm_count_max":max((f for _,_,f in items),default=None),
            "firm_count_below_20":sum(f<20 for _,_,f in items),
            "mean_ew_minus_vw_bp":rat(sum(diff),n),"mean_abs_ew_minus_vw_bp":rat(sum(map(abs,diff)),n),
            "weighting_sign_disagreement":sum(sign(a)!=sign(b) for a,b,_ in items),
            "ew_exceeds_vw":sum(b>a for a,b,_ in items),"zero_ties":sum(a==b for a,b,_ in items),
            "within_100bp":sum(abs(x)<=100 for x in diff)}


def correlation(items:list[tuple[int,int]])->dict:
    n=len(items)
    sx=sum(x for x,_ in items)
    sy=sum(y for _,y in items)
    vx=n*sum(x*x for x,_ in items)-sx*sx
    vy=n*sum(y*y for _,y in items)-sy*sy
    cov=n*sum(x*y for x,y in items)-sx*sy
    return {"n":n,"r_sign":(cov>0)-(cov<0) if n>=6 and vx>0 and vy>0 else None,
            "r_squared":rat(cov*cov,vx*vy) if n>=6 and vx>0 and vy>0 else None}


def fixed_weight(panel:dict,start:date,end:date)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed industry window")
    months=[m for m in axis("month") if start<=m<=end]
    values={c:{m:v for m in months if (v:=row(panel,m,c)) is not None} for c in SELECT}
    common=set.intersection(*(set(x) for x in values.values()))
    return {"start":start.isoformat(),"end":end.isoformat(),"native_months":len(months),"common_six_industries":len(common),
            "industries":{c:{"own":weight_stats(list(p.values())),"common":weight_stats([p[m] for m in sorted(common)])}
                          for c,p in values.items()}}


def btc_context(panel:dict,prices:dict,start:date,end:date)->dict:
    if (start,end) not in btc.WINDOWS:
        raise ValueError("fixed BTC window")
    months=[m for m in axis("month") if start<=m<=end]
    p={m:v for m in months if (v:=btc.btc_month(prices,m)) is not None}
    values={c:{m:v for m in p if (v:=row(panel,m,c)) is not None} for c in SELECT}
    common=set.intersection(*(set(x) for x in values.values()))
    return {"start":start.isoformat(),"end":end.isoformat(),"native_months":len(months),"BTC_complete":len(p),
            "six_industry_common":len(common),"industries":{c:{
                "VW_BTC_descriptive":correlation([(v[0],p[m]) for m,v in a.items() if m in common]),
                "EW_BTC_descriptive":correlation([(v[1],p[m]) for m,v in a.items() if m in common])}
                for c,a in values.items()},"historical_as_issued_eligible":0}


def receipt_bytes(root:Path,btc_root:Path)->bytes:
    panel,info=load(root)
    prices=btc.load_btc(btc_root)
    counts={k:{"rows":len(p),"missing_cells":sum(v is None for r in p.values() for v in r.values())} for k,p in panel.items()}
    result={"schema":"quantai-ff-industry-weighting-context-v1","classification":"private noncommercial retrospective portfolio research",
            "source":{"capture":info,"capture_sha256":RECEIPT_SHA,"BTC_sha256":btc.BTC_SHA,
                      "rights":"copyright Eugene F. Fama and Kenneth R. French; commercial terms unverified; Coin Metrics CC BY-NC4.0; no redistribution/commercial clearance"},
            "coverage":{"native_industries":len(COLUMNS),"native_month_labels":1204,"sections":counts},
            "method":{"industry":"US NYSE/AMEX/NASDAQ annual June SIC assignment; Hardw,Softw,Chips are broad industries NOT AI portfolio or S&P500; includes dividends",
                      "weighting":"value vs equal weighted published returns on identical monthly dates, difference in basis points; firm count not concentration/HHI or investor holdings",
                      "BTC":"calendar month complete price-only return, not equity total-return basis; same month labels not equal close clocks; no missing rows imputed",
                      "association":"exact signed r-squared (square of Pearson correlation plus sign), min six pairs, no regression/forecast or p-value; overlapping cohorts not evidence of causality",
                      "windows":"fixed industry 1990-99,2000-09,2010-19,2020-Oct26; separate BTC common 2015-19,2020-22,2023-Apr26; no winner selection",
                      "vintage":"provider recomputes return histories monthly and CRSP revisions possible; capture December26 2026; no prior as-issued evidence"},
            "weighting":[fixed_weight(panel,a,b) for a,b in WINDOWS],"BTC_context":[btc_context(panel,prices,a,b) for a,b in btc.WINDOWS],
            "claims":{"pure_AI_exposure":False,"as_issued":False,"causality":False,"forecast":False,"actual_orders":False,
                      "raw_rows_exported":False,"commercial_clearance":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
