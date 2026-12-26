"""Blocked official oil capture plus explicitly synthetic CSV/price diagnostic witness."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.paper.journal import read_bounded

EIA_BLOCKED_SHA="04579651cef6453422f8c9794dd52e798a6c15bb73c4405f5c918a0efc8b91e1"
FRED_BLOCKED_SHA="ef78197b8e46ee86be5acF7978da3502934411994785b8489d4aEEb0317ea7ce".lower()
HEADER=("observation_date","DCOILWTICO","DCOILBRENTEU")
PRICE=re.compile(r"-?(?:0|[1-9][0-9]{0,4})(?:\.[0-9]{1,2})?\Z")
WINDOWS=((2019,2020),(2021,2023),(2024,2026))
MIN_N=5
SCALE=1_000_000
MAX_ROWS=20000
MAX_BYTES=1_000_000


@dataclass(frozen=True)
class Row:
    day:date
    wti:int|None
    brent:int|None
    missing_wti:str|None
    missing_brent:str|None


def decode_price(value:str)->tuple[int|None,str|None]:
    if value in ("","."):
        return None, "blank" if value=="" else "dot"
    if not PRICE.fullmatch(value):
        raise ValueError("unsupported price token")
    ticks=Fraction(value)*100
    if ticks.denominator!=1 or abs(ticks)>1_000_000:
        raise ValueError("price outside synthetic witness bound")
    # Negative and zero prices explicitly retained, not converted to missing.
    return int(ticks),None


def parse_csv(raw:bytes)->tuple[Row,...]:
    """Synthetic contract parser: no assertion of an observed real CSV schema."""
    if not raw or len(raw)>MAX_BYTES or not raw.isascii():
        raise ValueError("bounded ASCII CSV required")
    reader=csv.reader(io.StringIO(raw.decode("ascii")),strict=True)
    try:
        header=next(reader)
    except StopIteration as exc:
        raise ValueError("empty CSV") from exc
    if tuple(header)!=HEADER:
        raise ValueError("unregistered header/units")
    rows=[]
    previous=date.min
    for parts in reader:
        if len(parts)!=3 or len(rows)>=MAX_ROWS:
            raise ValueError("unexpected CSV row width or cap")
        d=date.fromisoformat(parts[0])
        if parts[0]!=d.isoformat() or not date(2019,1,1)<=d<=date(2026,12,31) or d<=previous:
            raise ValueError("invalid, duplicate or unordered date")
        previous=d
        w,wm=decode_price(parts[1])
        b,bm=decode_price(parts[2])
        rows.append(Row(d,w,b,wm,bm))
    if not rows:
        raise ValueError("empty CSV")
    return tuple(rows)


def fixture_bytes()->bytes:
    """Intentionally invented arithmetic series; not any EIA/FRED observation."""
    output=io.StringIO(newline="")
    writer=csv.writer(output,lineterminator="\n")
    writer.writerow(HEADER)
    for year,month in ((2019,1),(2020,4),(2022,3),(2025,8),(2026,2)):
        d=date(year,month,1)
        dates=[d+timedelta(days=i) for i in range(22) if (d+timedelta(days=i)).weekday()<5]
        for i,day in enumerate(dates):
            w=1000+year%10*100+i*17
            b=1400+year%10*120-i*11
            if year==2020 and i==5:
                w=-2500  # deliberately fictional stress value
            if year==2020 and i==6:
                w=0
            def form(v:int)->str:
                return ("-" if v<0 else "")+f"{abs(v)//100}.{abs(v)%100:02d}"
            wt="." if i==3 else form(w)
            bt="" if i==10 else form(b)
            writer.writerow((day.isoformat(),wt,bt))
    return output.getvalue().encode("ascii")


def percent_change(a:int,b:int)->int|None:
    if type(a) is not int or type(b) is not int:
        raise ValueError("integer cent prices required")
    if a<=0 or b<=0:
        return None
    return round(Fraction((b-a)*100*SCALE,a))


def quantile(values:list[int],p:int)->int:
    if not values or p not in (5,50,95):
        raise ValueError("unsupported quantile")
    return sorted(values)[(len(values)*p+99)//100-1]


def summary(values:list[int])->dict:
    if len(values)<MIN_N:
        return {"count":len(values),"suppressed":True}
    return {"count":len(values),"suppressed":False,
            "negative_count":sum(v<0 for v in values),"zero_count":sum(v==0 for v in values),
            "mean_rounded":round(Fraction(sum(values),len(values))),
            "mean_abs_rounded":round(Fraction(sum(abs(v) for v in values),len(values))),
            "p05_nearest_rank":quantile(values,5),"p50_nearest_rank":quantile(values,50),
            "p95_nearest_rank":quantile(values,95)}


def analyze(rows:tuple[Row,...])->dict:
    if any(a.day>=b.day for a,b in zip(rows[:-1],rows[1:],strict=True)):
        raise ValueError("unordered rows")
    results={}
    for a,b in WINDOWS:
        window=[r for r in rows if a<=r.day.year<=b]
        paired=[r for r in window if r.wti is not None and r.brent is not None]
        counts={"source_labels":len(window),"both_levels_present":len(paired),
                "wti_missing_blank":sum(r.missing_wti=="blank" for r in window),
                "wti_missing_dot":sum(r.missing_wti=="dot" for r in window),
                "brent_missing_blank":sum(r.missing_brent=="blank" for r in window),
                "brent_missing_dot":sum(r.missing_brent=="dot" for r in window),
                "wti_negative_numeric":sum(r.wti is not None and r.wti<0 for r in window),
                "wti_zero_numeric":sum(r.wti==0 for r in window),
                "brent_negative_numeric":sum(r.brent is not None and r.brent<0 for r in window),
                "brent_zero_numeric":sum(r.brent==0 for r in window)}
        step={"candidate_pairs":max(0,len(window)-1),"long_gap":0,"missing_endpoint":0,
              "dollar_change_support":0,"nonpositive_endpoint_pct_excluded":0,"positive_pct_common_support":0}
        dollar_w=[]
        dollar_b=[]
        dollar_spread=[]
        pct_w=[]
        pct_b=[]
        for old,new in zip(window[:-1],window[1:],strict=True):
            if not 1<=(new.day-old.day).days<=4:
                step["long_gap"]+=1
            elif any(v is None for v in (old.wti,old.brent,new.wti,new.brent)):
                step["missing_endpoint"]+=1
            else:
                dw,db=new.wti-old.wti,new.brent-old.brent
                delta_spread=(new.brent-new.wti)-(old.brent-old.wti)
                if db-dw!=delta_spread:
                    raise ValueError("spread change identity failed")
                dollar_w.append(dw)
                dollar_b.append(db)
                dollar_spread.append(delta_spread)
                step["dollar_change_support"]+=1
                p_w,p_b=percent_change(old.wti,new.wti),percent_change(old.brent,new.brent)
                if p_w is None or p_b is None:
                    step["nonpositive_endpoint_pct_excluded"]+=1
                else:
                    pct_w.append(p_w)
                    pct_b.append(p_b)
                    step["positive_pct_common_support"]+=1
        if step["candidate_pairs"]!=step["long_gap"]+step["missing_endpoint"]+step["dollar_change_support"]:
            raise ValueError("change coverage mismatch")
        results[f"{a}-{b}"]={"coverage":counts,"pair_coverage":step,
            "same_date_level_cents_per_barrel":{"wti":summary([r.wti for r in paired]),
                 "brent":summary([r.brent for r in paired]),"brent_minus_wti":summary([r.brent-r.wti for r in paired])},
            "common_adjacent_change_cents":{"wti":summary(dollar_w),"brent":summary(dollar_b),"spread":summary(dollar_spread)},
            "positive_endpoint_pct_change_ticks":{"wti":summary(pct_w),"brent":summary(pct_b)},
            "spread_change_identity_ok":True}
    return results


def read_attempts(eia_path:Path,fred_path:Path)->dict:
    eia_raw=read_bounded(eia_path,4096)
    fred_raw=read_bounded(fred_path,4096)
    if hashlib.sha256(eia_raw).hexdigest()!=EIA_BLOCKED_SHA or hashlib.sha256(fred_raw).hexdigest()!=FRED_BLOCKED_SHA:
        raise ValueError("blocked acquisition receipt identity mismatch")
    eia=json.loads(eia_raw)
    fred=json.loads(fred_raw)
    if (len(eia)!=2 or any(x["status"]!=403 or x["reason"]!="HTTPError" for x in eia)
            or fred["status"]!="blocked" or fred["reason"]!="TimeoutError"
            or any("sha256" in x or "response_complete_utc" in x for x in (*eia,fred))):
        raise ValueError("unexpected blocked receipt")
    return {"EIA":eia,"FRED":fred}


def receipt_bytes(eia_path:Path,fred_path:Path)->bytes:
    attempts=read_attempts(eia_path,fred_path)
    fixture=fixture_bytes()
    result={"schema":"quantai-oil-reference-blocked-synthetic-witness-v1",
        "status":"actual_payload_blocked; generated synthetic witness only",
        "attempted_sources":{"receipts":attempts,"eia_blocked_receipt_sha256":EIA_BLOCKED_SHA,
            "fred_blocked_receipt_sha256":FRED_BLOCKED_SHA,
            "EIA_metadata":["https://www.eia.gov/dnav/pet/hist/rwtcd.htm","https://www.eia.gov/dnav/pet/hist/rbrted.htm"],
            "EIA_rights":"https://www.eia.gov/about/copyrights_reuse.php",
            "FRED_metadata":["https://fred.stlouisfed.org/series/DCOILWTICO","https://fred.stlouisfed.org/series/DCOILBRENTEU"],
            "FRED_rights":"https://fred.stlouisfed.org/legal/terms/","rights":"conditional-review only; no source payload admitted"},
        "fixture":{"classification":"invented deterministic data, not EIA or FRED records",
                   "sha256":hashlib.sha256(fixture).hexdigest(),"rows":len(parse_csv(fixture))},
        "protocol":{"expected_units":"nominal USD/barrel published spot reference, not an executable quote",
            "header":"synthetic expected FRED CSV contract, not verified actual response schema",
            "fixed_windows":[list(w) for w in WINDOWS],"integer_cents":True,"missing_tokens":["","."],
            "negative_zero_preserved":True,"ratio_requires_both_positive_endpoints":True,
            "common_support":"both series exact same labels, adjacent original rows <=4 calendar days; never fill or skip missing row",
            "pct_ticks":SCALE,"minimum_sample":MIN_N,"quantile":"nearest rank; exact rounded rational means"},
        "synthetic_results":analyze(parse_csv(fixture)),
        "claims":{"actual_source_rows_admitted":False,"real_prices_observed":False,"real_coverage_measured":False,
            "source_availability_verified":False,"forecast_or_edge":False,"causal_effect":False,
            "orders_authorized":False,"commercial_clearance":False,"raw_rows_exported":False},
        "limitations":["EIA HTTP403 and separate FRED export timeout; no retries or bypass",
                       "synthetic stress values are invented and not 2020 observed oil quotations",
                       "no true market calendar, historical vintage, real price support or data rights admission",
                       "published spot references not executable, no futures/return inference"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
