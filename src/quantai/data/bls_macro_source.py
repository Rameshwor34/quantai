"""Pinned BLS monthly CPI/CPS/CES research with exact Treasury/CFTC support."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_current_bridge as cot
from quantai.data import cftc_position_source as cbase
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded

URL="https://api.bls.gov/publicAPI/v2/timeseries/data/"
SOURCE="bls-macro-2017-2026.json"
SOURCE_SHA="b0b3b21e0db74cb8a669ef82d48a2a0953d3062237aa922869e9bbb41c2c81d6"
RECEIPT="bls-macro-source-receipt.json"
RECEIPT_SHA="4f54af2d0d469f9063ee22f3f325306eb9baab4688d53a93486d6ebf9a8438f8"
IDS=("CUUR0000SA0","CUSR0000SA0","LNS14000000","CES0000000001")
REQUEST={"seriesid":list(IDS),"startyear":"2017","endyear":"2026"}
REQUEST_SHA="684954be257f54c773912136f5334b6d00d6d3f54f755e3b1046df2013101e57"
FIRST=date(2017,1,1)
LAST=date(2026,11,1)
CAPTURE=datetime.fromisoformat("2026-12-26T06:43:52.530682+00:00")
START=datetime.fromisoformat("2026-12-26T06:43:51.842448+00:00")
MISSING=date(2025,10,1)
WINDOWS=((2018,2019),(2020,2022),(2023,2024),(2025,2026))
SCALE=1_000_000  # exact rounded ticks per percentage point
MIN_N=12
MONTH_NAMES=("January","February","March","April","May","June","July","August","September","October","November","December")


@dataclass(frozen=True)
class Observation:
    value: int|None  # CPI millipoints, CPS tenths-percent, CES thousands
    flag: str|None


def shift(m: date,n: int) -> date:
    if m.day!=1 or type(n) is not int:
        raise ValueError("calendar month required")
    y,i=divmod(m.year*12+m.month-1+n,12)
    return date(y,i+1,1)


def months(a:date,b:date)->tuple[date,...]:
    out=[]
    while a<=b:
        out.append(a)
        a=shift(a,1)
    return tuple(out)


def pairs(items:list[tuple])->dict:
    out={}
    for k,v in items:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k]=v
    return out


def bad_constant(value:str):
    raise ValueError("nonfinite JSON constant")


def json_checked(raw:bytes)->dict:
    if not raw or len(raw)>1_000_000:
        raise ValueError("invalid JSON size")
    result=json.loads(raw,object_pairs_hook=pairs,parse_constant=bad_constant)
    if not isinstance(result,dict):
        raise ValueError("expected JSON object")
    return result


def pinned(path:Path,sha:str,cap:int)->bytes:
    raw=read_bounded(path,cap)
    if hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("source SHA mismatch")
    return raw


def parse_observation(row:dict,sid:str)->tuple[date,Observation]:
    if not isinstance(row,dict) or set(row) not in (
        {"year","period","periodName","value","footnotes"},
        {"year","period","periodName","latest","value","footnotes"}):
        raise ValueError("unregistered row fields")
    y,p=row["year"],row["period"]
    if not isinstance(y,str) or not re.fullmatch(r"20(?:17|18|19|20|21|22|23|24|25|26)",y):
        raise ValueError("unregistered year")
    if not isinstance(p,str) or not re.fullmatch(r"M(?:0[1-9]|1[0-2])",p):
        raise ValueError("unregistered monthly period (annual M13 excluded)")
    d=date(int(y),int(p[1:]),1)
    if not FIRST<=d<=LAST or row["periodName"]!=MONTH_NAMES[d.month-1]:
        raise ValueError("month name/label mismatch")
    if ("latest" in row)!=(d==LAST) or (d==LAST and row["latest"]!="true"):
        raise ValueError("latest marker mismatch")
    foot=row["footnotes"]
    if foot==[{}]:
        flag=None
    elif foot==[{"code":"X","text":"Data unavailable due to the 2025 lapse in appropriations"}] and sid in IDS[:2] and d==MISSING:
        flag="shutdown_missing"
    elif foot==[{"code":"9","text":"Data unavailable due to the 2025 lapse in appropriations."}] and sid==IDS[2] and d==MISSING:
        flag="shutdown_missing"
    elif foot==[{"code":"12","text":"January 2026 estimates were revised to incorporate updated population controls. For more information, see www.bls.gov/cps/documentation.htm#pop."}] and sid==IDS[2] and d==date(2026,1,1):
        flag="population_control_revision"
    elif foot==[{"code":"P","text":"preliminary"}] and sid==IDS[3] and d in (date(2026,10,1),date(2026,11,1)):
        flag="preliminary"
    else:
        raise ValueError("unknown or misplaced BLS footnote")
    expected_flag=("shutdown_missing" if d==MISSING and sid!=IDS[3] else
                   "population_control_revision" if sid==IDS[2] and d==date(2026,1,1) else
                   "preliminary" if sid==IDS[3] and d in (date(2026,10,1),date(2026,11,1)) else None)
    if flag!=expected_flag:
        raise ValueError("missing registered BLS footnote")
    v=row["value"]
    if v=="-" and flag=="shutdown_missing":
        return d,Observation(None,flag)
    if flag=="shutdown_missing" or not isinstance(v,str):
        raise ValueError("value/status mismatch")
    pattern=r"[0-9]{1,4}\.[0-9]{3}" if sid in IDS[:2] else r"[0-9]{1,2}\.[0-9]" if sid==IDS[2] else r"[0-9]{1,7}"
    if sid not in IDS or not re.fullmatch(pattern,v):
        raise ValueError("source units/precision mismatch")
    n=int(v.replace(".",""))
    if sid==IDS[2] and not 0<=n<=1000 or sid!=IDS[2] and n<=0:
        raise ValueError("source level outside bound")
    return d,Observation(n,flag)


def parse_payload(raw:bytes)->dict[str,dict[date,Observation]]:
    obj=json_checked(raw)
    if (set(obj)!={"status","responseTime","message","Results"} or obj["status"]!="REQUEST_SUCCEEDED"
            or type(obj["responseTime"]) is not int or not 0<=obj["responseTime"]<=1_000_000 or obj["message"]!=[]
            or type(obj["Results"]) is not dict or set(obj["Results"])!={"series"}
            or not isinstance(obj["Results"]["series"],list) or len(obj["Results"]["series"])!=4):
        raise ValueError("unexpected API status or schema")
    out={}
    expected=months(FIRST,LAST)
    for s in obj["Results"]["series"]:
        if set(s)!={"seriesID","data"} or s["seriesID"] not in IDS or s["seriesID"] in out:
            raise ValueError("unregistered or duplicate series")
        sid=s["seriesID"]
        if not isinstance(s["data"],list) or len(s["data"])!=len(expected):
            raise ValueError("unexpected monthly record count")
        parsed=[parse_observation(row,sid) for row in s["data"]]
        if tuple(d for d,_ in parsed)!=tuple(reversed(expected)):
            raise ValueError("duplicate/out-of-order/missing month")
        series=dict(parsed)
        missing={d for d,v in series.items() if v.value is None}
        expected_missing={MISSING} if sid!=IDS[3] else set()
        if missing!=expected_missing:
            raise ValueError("unexpected missing-value pattern")
        out[sid]=series
    if set(out)!=set(IDS):
        raise ValueError("series cohort mismatch")
    return out


def load_bls(root:Path)->tuple[dict,dict]:
    receipt=json_checked(pinned(root/RECEIPT,RECEIPT_SHA,4096))
    if receipt!={"source":URL,"method":"POST","request":REQUEST,"request_sha256":REQUEST_SHA,
                 "request_start_utc":START.isoformat(),"response_complete_utc":CAPTURE.isoformat(),
                 "status":200,"bytes":42111,"sha256":SOURCE_SHA}:
        raise ValueError("source acquisition mismatch")
    if hashlib.sha256(json.dumps(REQUEST,sort_keys=True,separators=(",",":")).encode()).hexdigest()!=REQUEST_SHA:
        raise ValueError("request identity mismatch")
    raw=pinned(root/SOURCE,SOURCE_SHA,1_000_000)
    if len(raw)!=receipt["bytes"]:
        raise ValueError("source byte count mismatch")
    return parse_payload(raw),receipt


def percent(a:int,b:int)->int:
    if type(a) is not int or type(b) is not int or a<=0 or b<=0:
        raise ValueError("positive index levels required")
    return round(Fraction((b-a)*100*SCALE,a))


def features(data:dict,m:date)->tuple[dict|None,bool]:
    previous=shift(m,-1)
    annual=shift(m,-12)
    items=[(IDS[0],annual),(IDS[0],m),(IDS[0],previous),(IDS[1],previous),(IDS[1],m),
           (IDS[2],previous),(IDS[2],m),(IDS[3],previous),(IDS[3],m)]
    vals=[data[k].get(d) for k,d in items]
    if any(v is None or v.value is None for v in vals):
        return None,False
    a,b,c,e,f,g,h,i,j=[v.value for v in vals]
    result={"cpi_nsa_yoy_pct_ticks":percent(a,b),"cpi_nsa_mom_pct_ticks":percent(c,b),
            "cpi_sa_mom_pct_ticks":percent(e,f),"unemployment_mom_tenths_pp":h-g,
            "payroll_mom_thousands":j-i}
    flagged=any(v.flag is not None for v in vals)
    return result,flagged


def sign(v:int)->int:
    return int(v>0)-int(v<0)


def summary(rows:list[dict])->dict:
    if len(rows)<MIN_N:
        return {"months":len(rows),"suppressed":True}
    return {"months":len(rows),"suppressed":False,
            "means_in_named_units_rounded":{k:round(Fraction(sum(r[k] for r in rows),len(rows))) for k in sorted(rows[0])},
            "cpi_nsa_vs_sa_mom_sign_disagreement":sum(sign(r["cpi_nsa_mom_pct_ticks"])!=sign(r["cpi_sa_mom_pct_ticks"]) for r in rows),
            "unemployment_up_payroll_down":sum(r["unemployment_mom_tenths_pp"]>0 and r["payroll_mom_thousands"]<0 for r in rows)}


def treasury_means(data:dict)->dict[date,int]:
    nominal,real=data["nominal"].rows,data["real"].rows
    all_days=set(nominal)|set(real)
    groups=defaultdict(list)
    for d in sorted(all_days):
        m=d.replace(day=1)
        a=nominal.get(d,{}).get("10 Yr")
        b=real.get(d,{}).get("10 YR")
        val=Fraction(a-b)*100 if a is not None and b is not None else None
        if val is not None and val.denominator!=1:
            raise ValueError("unexpected quoted Treasury bp")
        groups[m].append((d,int(val) if val is not None else None))
    out={}
    for m,rows in groups.items():
        if (len(rows)>=15 and (rows[0][0]-m).days<=4 and (shift(m,1)-rows[-1][0]).days<=5
                and all(v is not None for _,v in rows)):
            out[m]=round(Fraction(sum(v for _,v in rows),len(rows)))
    return out


def cot_months(rows:list[cbase.Row],expected:tuple[date,...])->set[date]:
    source_end={}
    for d in expected:
        m=d.replace(day=1)
        source_end[m]=max(d,source_end.get(m,d))
    valid=defaultdict(set)
    for r in rows:
        if r.code in cot.CODES and not any(r.errors):
            valid[r.day].add(r.code)
    return {m for m,d in source_end.items()
            if (shift(m,1)-d).days<=8 and valid[d]==set(cot.CODES)}


def load_cot(root:Path)->tuple[set[date],dict]:
    entries=json.loads(cbase.pinned(root/cot.RECEIPT,cot.RECEIPT_SHA,4096),object_pairs_hook=pairs,parse_constant=bad_constant)
    if not isinstance(entries,list) or len(entries)!=2:
        raise ValueError("unexpected CFTC receipt")
    coverage=set()
    pins={}
    for year,e in zip((2025,2026),entries,strict=True):
        s=cot.spec(year)
        if e["year"]!=year or e["sha256"]!=s.sha or e["status"]!=200 or e["bytes"]!=s.archive_bytes:
            raise ValueError("CFTC source receipt mismatch")
        rows=cot.parse_archive(cbase.pinned(root/s.file,s.sha,4_000_000),year)
        coverage|=cot_months(rows,cot.axis(year))
        pins[str(year)]={"sha256":s.sha,"response_complete_utc":e["response_complete_utc"]}
    return coverage,pins


def study(data:dict,tsy_months:dict,cftc_months:set)->dict:
    out={}
    for a,b in WINDOWS:
        axis=months(date(a,1,1),min(date(b,12,1),LAST))
        observations=[]
        clean=[]
        tsy_rows=[]
        cot_support=0
        n_tsy=0
        n_cot=0
        for m in axis:
            value,flagged=features(data,m)
            n_tsy+=m in tsy_months
            n_cot+=m in cftc_months
            if value is None:
                continue
            observations.append(value)
            if not flagged:
                clean.append(value)
            if m in cftc_months:
                cot_support+=1
            if m in tsy_months:
                tsy_rows.append({**value,"treasury_10y_nominal_minus_real_month_mean_bp":tsy_months[m]})
        out[f"{a}-{b}"]={"calendar_months":len(axis),"all_macro_feature_support":summary(observations),
                         "missing_macro_features":len(axis)-len(observations),
                         "excluding_flagged_endpoint_macro_support":summary(clean),
                         "flagged_macro_feature_months":len(observations)-len(clean),
                         "treasury_month_support":n_tsy,
                         "macro_and_treasury_same_month":summary(tsy_rows),
                         "cftc_terminal_month_coverage":n_cot,
                         "macro_and_cftc_same_month_coverage":cot_support}
    return out


def availability(issue:datetime)->str:
    if issue.tzinfo is None or issue.utcoffset()!=timedelta(0):
        raise ValueError("aware UTC issue required")
    return "capture_not_observed_yet" if issue<CAPTURE else "captured_snapshot_available_not_as_issued"


def receipt_bytes(bls_root:Path,treasury_root:Path,cftc_root:Path)->bytes:
    data,receipt=load_bls(Path(bls_root))
    for n in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        # Same local path-admission helper, then native exact Treasury admission.
        _checked_local_path(Path(treasury_root)/n,exists=True)
    treas=tsy.load_pinned_sources(Path(treasury_root))
    cftc,pins=load_cot(Path(cftc_root))
    result={
        "schema":"quantai-bls-macro-common-support-v1",
        "status":"official latest-capture macro source, local descriptive evidence",
        "sources":{"BLS":{"receipt_sha256":RECEIPT_SHA,"acquisition":receipt,
            "documentation":"https://www.bls.gov/developers/api_unix_v2.htm",
            "rights":"https://www.bls.gov/opub/copyright-information.htm",
            "attribution":"U.S. Bureau of Labor Statistics","scope":"public-domain published data with attribution; local only, no commercial clearance"},
            "Treasury":{"receipt_sha256":tsy.RECEIPT_SHA256,"archive_pins":{s.key:s.sha256 for s in tsy.SOURCES},
                        "metadata":tsy.METHODOLOGY_URL,"scope":"conditional-review; historical archive through 2024"},
            "CFTC":{"receipt_sha256":cot.RECEIPT_SHA,"archives":pins,"metadata":cbase.INDEX,"scope":"conditional-review; captured 2025–26 futures report coverage only"}},
        "series":{"CUUR0000SA0":"CPI-U all items US city average NSA index 1982–84=100",
                  "CUSR0000SA0":"same CPI-U SA index 1982–84=100",
                  "LNS14000000":"CPS national unemployment age 16+ SA percent",
                  "CES0000000001":"CES national nonfarm payroll total SA thousands of jobs"},
        "series_coverage":{k:{"returned_months":len(v),"nonmissing":sum(x.value is not None for x in v.values()),
                             "flags":dict(Counter(x.flag for x in v.values() if x.flag)),
                             "absent_requested_months":1} for k,v in data.items()},
        "capture_gate":{"before_response_complete":availability(CAPTURE-timedelta(microseconds=1)),
                        "at_response_complete":availability(CAPTURE),
                        "as_issued_verified":False},
        "protocol":{"windows":[list(w) for w in WINDOWS],"latest_reference_month":LAST.isoformat(),
            "macro_features":"CPI-U NSA yoy and NSA/SA mom exact ratio; CPS SA adjacent unemployment pp difference; CES SA adjacent payroll thousands difference",
            "scale_ticks_per_pct_point":SCALE,"missing_policy":"explicit shutdown missing and absent December 2026 never filled, previous and annual endpoints exact",
            "flag_sensitivity":"exclude features if any required endpoint preliminary or population-control revision; absence of flag not no revisions",
            "treasury":"same-date 10-year nominal-real par yield spread bp, monthly mean on >=15 complete shared dates with edge gap <=4 calendar days; no interpolation",
            "cftc":"latest provider report label in month within seven calendar days of month-end, four selected code rows reconciled; coverage only, never pool contracts",
            "same_month_observation_only":True,"minimum_cell_count":MIN_N,"rounding":"exact rational nearest ties-even integer named units"},
        "results":study(data,treasury_means(treas),cftc),
        "limitations":["CPI SA factors can be revised up to five years; payroll benchmarking and CPS population controls revise estimates",
                       "October 2025 CPI and CPS unavailable, CES available; distinct household and establishment survey definitions",
                       "December 2026 absent as capture on December 26; do not call it a late release",
                       "latest-capture monthly observations not original release timestamps or decision-time data",
                       "realized trailing CPI inflation and nominal-real par yield spread differ in horizon and interpretation; no expected-inflation error",
                       "Treasury archive ends 2024; no filled current quotes; CFTC terminal labels are positioning coverage only",
                       "no independence/causal claim, no forecast model, no portfolio returns"],
        "claims":{"as_issued_verified":False,"historical_availability_verified":False,"forecast_edge":False,
                  "causality_verified":False,"portfolio_valuation":False,"actual_orders":False,
                  "commercial_clearance":False,"raw_rows_exported":False},
    }
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
