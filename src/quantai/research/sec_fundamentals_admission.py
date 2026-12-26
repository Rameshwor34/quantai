"""Offline SEC public company-concept/submissions admission; no network or trading."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from quantai.paper.journal import _checked_local_path, read_bounded

SCHEMA="quantai-sec-fundamentals-manifest-v1"
TAGS={"Assets":"instant","RevenueFromContractWithCustomerExcludingAssessedTax":"duration"}
FORMS=("10-K","10-K/A","10-Q","10-Q/A")
CAP=2_000_000
MAX_FACTS=5000
MAX_FILINGS=2500
NY=ZoneInfo("America/New_York")
SOURCE_POLICY="https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data"
API_DOC="https://www.sec.gov/search-filings/edgar-application-programming-interfaces"


def exact_json(raw:bytes):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def reject(_):
        raise ValueError("nonfinite JSON")
    if not 0<len(raw)<=CAP:
        raise ValueError("JSON byte bound")
    try:
        obj=json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_float=Decimal,parse_constant=reject)
    except (RecursionError,UnicodeError,OverflowError) as exc:
        raise ValueError("JSON parse bound") from exc
    stack=[(obj,0)]
    count=0
    while stack:
        x,d=stack.pop()
        count+=1
        if d>20 or count>200_000:
            raise ValueError("JSON structural bound")
        if isinstance(x,dict):
            stack.extend((v,d+1) for v in x.values())
        elif isinstance(x,list):
            stack.extend((v,d+1) for v in x)
    return obj


def pin(raw:bytes,digest:str)->None:
    if not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest) or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("source SHA pin")


def local(root:Path,name:str,cap:int=CAP)->bytes:
    if name not in ("manifest.json","concept.json","submissions.json"):
        raise ValueError("fixed source basenames")
    target=root/name
    _checked_local_path(target,exists=True)
    return read_bounded(target,cap)


def day(s:str)->date:
    if not isinstance(s,str):
        raise ValueError("date")
    d=date.fromisoformat(s)
    if d.isoformat()!=s or not date(1994,1,1)<=d<=date(2100,12,31):
        raise ValueError("canonical date")
    return d


def instant(s:str)->datetime:
    if not isinstance(s,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)",s):
        raise ValueError("explicit UTC instant")
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.utcoffset()!=timedelta(0) or not 1994<=d.year<=2100:
        raise ValueError("UTC range")
    return d


def cik(v)->str:
    if type(v) is int and 0<v<=9_999_999_999:
        return f"{v:010}"
    if isinstance(v,str) and re.fullmatch(r"[0-9]{1,10}",v) and int(v)>0:
        return v.zfill(10)
    raise ValueError("CIK")


def accession(s:str)->str:
    if not isinstance(s,str) or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}",s):
        raise ValueError("accession")
    return s


def amount(v)->str:
    if type(v) is int:
        v=Decimal(v)
    if not isinstance(v,Decimal) or not v.is_finite() or abs(v)>10**18 or abs(v.as_tuple().exponent)>12:
        raise ValueError("USD numeric bound")
    return format(v.normalize(),"f") if v else "0"


def source_url(c:str,tag:str,kind:str)->str:
    if kind=="concept":
        return f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c}/us-gaap/{tag}.json"
    if kind=="submissions":
        return f"https://data.sec.gov/submissions/CIK{c}.json"
    raise ValueError("source family")


def manifest(raw:bytes)->dict:
    m=exact_json(raw)
    if not isinstance(m,dict) or set(m)!={"schema","classification","cik","taxonomy","tag","unit","sources","queries"} or m["schema"]!=SCHEMA:
        raise ValueError("manifest schema")
    if m["classification"] not in ("generated_fixture","user_supplied_unverified_SEC_export") or m["taxonomy"]!="us-gaap" or m["tag"] not in TAGS or m["unit"]!="USD":
        raise ValueError("fixed pilot scope")
    c=cik(m["cik"])
    if m["cik"]!=c:
        raise ValueError("canonical manifest CIK")
    if not isinstance(m["sources"],dict) or set(m["sources"])!={"concept","submissions"}:
        raise ValueError("two source descriptors")
    for kind,s in m["sources"].items():
        if (not isinstance(s,dict) or set(s)!={"sha256","bytes","url","captured_utc"}
                or not isinstance(s["sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",s["sha256"])
                or type(s["bytes"]) is not int or not 0<s["bytes"]<=CAP or s["url"]!=source_url(c,m["tag"],kind)):
            raise ValueError("source descriptor")
        instant(s["captured_utc"])
    if not isinstance(m["queries"],list) or not 1<=len(m["queries"])<=8:
        raise ValueError("bounded queries")
    seen=set()
    for q in m["queries"]:
        if not isinstance(q,dict) or set(q)!={"period_start","period_end","cutoff_utc","mode"} or q["mode"] not in ("capture_only","retrospective_proxy"):
            raise ValueError("query shape/mode")
        end=day(q["period_end"])
        if TAGS[m["tag"]]=="instant":
            if q["period_start"] is not None:
                raise ValueError("instant fact cannot use start")
        else:
            start=day(q["period_start"])
            if not (61<=(end-start).days+1<=121 or 335<=(end-start).days+1<=395):
                raise ValueError("duration scope: exact quarter or annual only")
        cut=instant(q["cutoff_utc"])
        if cut.date()<end:
            raise ValueError("query before period end")
        key=tuple(q[k] for k in ("period_start","period_end","cutoff_utc","mode"))
        if key in seen:
            raise ValueError("duplicate query")
        seen.add(key)
    return m


def submissions(obj,m:dict)->tuple[dict,int]:
    if not isinstance(obj,dict) or cik(obj.get("cik"))!=m["cik"]:
        raise ValueError("submissions CIK")
    f=obj.get("filings")
    if not isinstance(f,dict) or not isinstance(f.get("recent"),dict) or not isinstance(f.get("files"),list):
        raise ValueError("submissions recent/files shape")
    fields=("accessionNumber","filingDate","acceptanceDateTime","form")
    recent=f["recent"]
    if any(not isinstance(recent.get(k),list) for k in fields):
        raise ValueError("recent parallel arrays")
    n=len(recent[fields[0]])
    if not 0<n<=MAX_FILINGS or any(len(recent[k])!=n for k in fields):
        raise ValueError("submission array cardinality")
    out={}
    cap=instant(m["sources"]["submissions"]["captured_utc"])
    for a,fd,t,form in zip(*(recent[k] for k in fields),strict=True):
        a=accession(a)
        if a in out or not isinstance(form,str) or len(form)>20:
            raise ValueError("duplicate accession/form")
        dt=instant(t)  # no naive or guessed timezone
        filed=day(fd)
        if dt>cap or filed>cap.date():
            raise ValueError("post-capture filing")
        out[a]=(filed,dt,form)
    if len(f["files"])>100:
        raise ValueError("older filing reference bound")
    return out,len(f["files"])


def facts(obj,m:dict)->tuple[list[dict],int]:
    if (not isinstance(obj,dict) or cik(obj.get("cik"))!=m["cik"] or obj.get("taxonomy")!=m["taxonomy"]
            or obj.get("tag")!=m["tag"] or not isinstance(obj.get("units"),dict)):
        raise ValueError("concept identity")
    units=obj["units"]
    if "USD" not in units or not isinstance(units["USD"],list) or not 0<len(units["USD"])<=MAX_FACTS or len(units)>20:
        raise ValueError("USD native rows")
    seen={}
    cap=instant(m["sources"]["concept"]["captured_utc"])
    for r in units["USD"]:
        required={"accn","end","val","form","filed"}
        allowed=required|{"start","fy","fp","frame"}
        if not isinstance(r,dict) or not required<=set(r) or not set(r)<=allowed:
            raise ValueError("native fact fields")
        a=accession(r["accn"])
        end=day(r["end"])
        filed=day(r["filed"])
        if filed<end or filed>cap.date():
            raise ValueError("native fact date chronology")
        if TAGS[m["tag"]]=="instant":
            if "start" in r:
                raise ValueError("unexpected instant start")
            start=None
        else:
            start=day(r.get("start"))
            if start>end:
                raise ValueError("native duration")
        if not isinstance(r["form"],str) or len(r["form"])>20:
            raise ValueError("native form")
        v=amount(r["val"])
        item={"accn":a,"start":start.isoformat() if start else None,"end":end.isoformat(),"value":v,
              "filed":filed.isoformat(),"form":r["form"]}
        key=(a,item["start"],item["end"])
        if key in seen and seen[key]!=item:
            raise ValueError("conflicting same accession fact")
        seen[key]=item
    return list(seen.values()),len(units)-1


def eligible_time(filed:date,accepted:datetime)->datetime:
    # Conservative documented proxy, NOT SEC first dissemination timestamp.
    next_local=datetime.combine(filed+timedelta(days=1),datetime.min.time(),tzinfo=NY).astimezone(UTC)
    return max(next_local,accepted+timedelta(hours=24))


def hash_obj(obj)->str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def evaluate(rows:list[dict],sub:dict,m:dict,q:dict)->dict:
    cutoff=instant(q["cutoff_utc"])
    cap=max(instant(s["captured_utc"]) for s in m["sources"].values())
    counts=Counter()
    candidates=[]
    for f in rows:
        if f["start"]!=q["period_start"] or f["end"]!=q["period_end"]:
            continue
        counts["matching_exact_period"]+=1
        if f["form"] not in FORMS:
            counts["excluded_form"]+=1
            continue
        if f["accn"] not in sub:
            counts["no_recent_accession_match"]+=1
            continue
        filed,accepted,form=sub[f["accn"]]
        if filed.isoformat()!=f["filed"] or form!=f["form"] or accepted.date()<day(f["end"]):
            counts["join_conflict"]+=1
            continue
        t=eligible_time(filed,accepted)
        if t>=cutoff:
            counts["not_strictly_prior_proxy"]+=1
            continue
        if q["mode"]=="capture_only" and cap>=cutoff:
            counts["capture_not_strictly_prior"]+=1
            continue
        candidates.append((accepted,f))
    counts["eligible"]=len(candidates)
    chosen=None
    state="no_eligible_fact"
    if candidates:
        latest=max(a for a,_ in candidates)
        top=[f for a,f in candidates if a==latest]
        if len({f["value"] for f in top})>1:
            state="ambiguous_latest_accepted_fact"
        else:
            chosen=min(top,key=lambda x:x["accn"])
            state="selected_latest_accepted_fact"
    return {"query":q,"counts":dict(counts),"state":state,
            "eligible_distinct_values":len({f["value"] for _,f in candidates}),
            "eligible_amendments":sum(f["form"].endswith("/A") for _,f in candidates),
            "selected_fact_commitment":hash_obj(chosen) if chosen else None,
            "selected_value_exported":False,"historical_first_dissemination_verified":False,
            "source_as_issued_verified":False}


def receipt_bytes(root:Path,manifest_sha:str)->bytes:
    raw=local(root,"manifest.json",32768)
    pin(raw,manifest_sha)
    m=manifest(raw)
    payload={}
    for kind,s in m["sources"].items():
        b=local(root,kind+".json")
        pin(b,s["sha256"])
        if len(b)!=s["bytes"]:
            raise ValueError("source byte count")
        payload[kind]=exact_json(b)
    sub,older=submissions(payload["submissions"],m)
    rows,other=facts(payload["concept"],m)
    result={"schema":"quantai-sec-fundamentals-admission-v1","classification":m["classification"],
            "manifest_sha256":manifest_sha,"source_pins":{k:s["sha256"] for k,s in m["sources"].items()},
            "scope":{"taxonomy":m["taxonomy"],"tag":m["tag"],"unit":m["unit"],"issuer_commitment":hash_obj(m["cik"])},
            "coverage":{"recent_submissions":len(sub),"older_history_references_not_loaded":older,
                        "unique_USD_native_facts":len(rows),"other_unit_groups_not_used":other},
            "queries":[evaluate(rows,sub,m,q) for q in m["queries"]],
            "limitations":["local user-declared capture and source identity; no independent SEC acquisition or authentication",
                           "company concept current aggregation may revise history; accepted and official filed date differ",
                           "retrospective proxy max(accepted+24h, next New York midnight after filed date), not first dissemination",
                           "missing older submissions not fabricated; exact period, no quarterly/YTD conversion or inferred amendments",
                           "actual acquisition not attempted without authorized identifying contact; prior bulk access failed"],
            "policy":{"fair_access":SOURCE_POLICY,"API":API_DOC,"rights":"public free endpoints; no raw distribution or commercial clearance"},
            "claims":{"actual_official_capture_verified":False,"historical_as_issued":False,"forecast":False,
                      "investment_signal":False,"actual_orders":False,"commercial_clearance":False,"raw_facts_exported":False}}
    result["aggregate_sha256"]=hash_obj(result)
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"



def generated_fixture()->dict[str,bytes]:
    """Entirely invented issuer/facts, deliberately not labelled actual SEC data."""
    c="9999999999"
    tag="Assets"
    a,b,c2=("0000000001-24-000001","0000000001-24-000002","0000000001-25-000003")
    rows=[{"end":"2023-12-31","val":100,"accn":a,"form":"10-K","filed":"2024-02-01"},
          {"end":"2023-12-31","val":110,"accn":b,"form":"10-K/A","filed":"2024-03-01"},
          {"end":"2023-12-31","val":120,"accn":c2,"form":"10-K","filed":"2025-02-01"},
          {"end":"2023-12-31","val":1000,"accn":"0000000001-24-000004","form":"10-K","filed":"2024-03-02"}]
    concept={"cik":int(c),"taxonomy":"us-gaap","tag":tag,"entityName":"GENERATED FIXTURE",
             "units":{"USD":rows,"EUR":[]}}
    sub={"cik":c,"filings":{"recent":{"accessionNumber":[a,b,c2],
          "filingDate":["2024-02-01","2024-03-01","2025-02-01"],
          "acceptanceDateTime":["2024-02-01T20:00:00Z","2024-03-01T20:00:00Z","2025-02-01T20:00:00Z"],
          "form":["10-K","10-K/A","10-K"]},"files":[{"name":"GENERATED_OLDER_NOT_FETCHED.json"}]}}
    raw={k:json.dumps(v,sort_keys=True,separators=(",",":")).encode()+b"\n" for k,v in (("concept",concept),("submissions",sub))}
    queries=[{"period_start":None,"period_end":"2023-12-31","cutoff_utc":cut,"mode":mode}
             for cut,mode in (("2024-02-02T19:59:59Z","retrospective_proxy"),("2024-02-03T00:00:00Z","retrospective_proxy"),
               ("2024-03-03T00:00:00Z","retrospective_proxy"),("2024-03-03T00:00:00Z","capture_only"),
               ("2025-03-01T00:00:00Z","capture_only"))]
    m={"schema":SCHEMA,"classification":"generated_fixture","cik":c,"taxonomy":"us-gaap","tag":tag,"unit":"USD",
       "sources":{k:{"sha256":hashlib.sha256(v).hexdigest(),"bytes":len(v),"url":source_url(c,tag,k),
                     "captured_utc":"2025-02-02T00:00:00Z"} for k,v in raw.items()},"queries":queries}
    return {**{k+".json":v for k,v in raw.items()},"manifest.json":json.dumps(m,sort_keys=True,separators=(",",":")).encode()+b"\n"}
