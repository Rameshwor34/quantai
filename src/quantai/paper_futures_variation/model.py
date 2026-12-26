"""Strict static-position fictional variation-settlement evidence."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import (
    bounded_int,
    canonical,
    choice,
    clock,
    exact_fields,
    identifier,
    strict_json,
)

MAX_BYTES=256*1024
CURRENCIES={"USD":2,"EUR":2,"JPY":0}
COMMON={"ordinal","id","kind","contract","period","source_at","observed_at"}
FIELDS={"mark":{"price_ticks"},"cash":{"currency","signed_minor"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","contracts","events","reviews"})
    choice(d["schema"],{"quantai.generated-futures-variation.fixture.v1"},"schema")
    choice(d["mode"],{"generated-fixed-position-cash-claims-only"},"mode")
    contracts=d["contracts"]
    if type(contracts) is not list or not 1<=len(contracts)<=8:
        raise ValueError("bounded generated contracts required")
    names={}
    for c in contracts:
        exact_fields(c,{"id","currency","minor_units","signed_contracts","minor_per_tick_per_contract","periods"})
        identifier(c["id"])
        if c["id"] in names or not c["id"].startswith("generated-"):
            raise ValueError("distinct generated contract identifier required")
        names[c["id"]]=c
        choice(c["currency"],set(CURRENCIES),"currency")
        if type(c["minor_units"]) is not int or c["minor_units"]!=CURRENCIES[c["currency"]]:
            raise ValueError("explicit currency minor-unit scale differs")
        q=bounded_int(c["signed_contracts"],"fixed signed contracts",-10000,10000)
        if q==0:
            raise ValueError("nonzero fictional fixed position required")
        bounded_int(c["minor_per_tick_per_contract"],"cash multiplier per tick",1,1000000)
        periods=c["periods"]
        if type(periods) is not list or not 2<=len(periods)<=16:
            raise ValueError("explicit base and settlement marks required")
        prev=-1
        for i,p in enumerate(periods):
            exact_fields(p,{"index","mark_at","due_at"})
            at=clock(p["mark_at"])[0]
            if type(p["index"]) is not int or p["index"]!=i or at<=prev:
                raise ValueError("strict scheduled period index or clock differs")
            prev=at
            if i==0:
                if p["due_at"] is not None:
                    raise ValueError("base mark has no variation cash due")
            elif clock(p["due_at"])[0]<=at:
                raise ValueError("explicit cash due must follow scheduled mark")
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=160:
        raise ValueError("bounded observation tape required")
    prev=-1
    for i,r in enumerate(events,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported evidence event")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observation ordinal required")
        identifier(r["id"])
        identifier(r["contract"])
        if r["contract"] not in names:
            raise ValueError("unknown fictional contract")
        c=names[r["contract"]]
        idx=bounded_int(r["period"],"period",0,len(c["periods"])-1)
        nominated=clock(c["periods"][idx]["mark_at"])[0]
        src,obs=(clock(r[k])[0] for k in ("source_at","observed_at"))
        if src>obs or obs<prev:
            raise ValueError("source/observation chronology invalid")
        prev=obs
        if r["kind"]=="mark":
            if src!=nominated:
                raise ValueError("mark source clock not declared boundary")
            bounded_int(r["price_ticks"],"signed price ticks",-10000000,10000000)
        else:
            if idx==0 or src<=nominated or r["currency"]!=c["currency"]:
                raise ValueError("cash claim wrong currency, period or source clock")
            bounded_int(r["signed_minor"],"cash claim",-10**19,10**19)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded review windows required")
    names_seen=set()
    prev=-1
    prev_cut=0
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(events))
        if (w["id"] in names_seen or at<=prev or cut<prev_cut
                or clock(events[cut-1]["observed_at"])[0]>at
                or (cut<len(events) and clock(events[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must be entire observed prefix")
        names_seen.add(w["id"])
        prev,prev_cut=at,cut
        exact_fields(w["coverage"],set(names))
        for state in w["coverage"].values():
            choice(state,{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated variation fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated variation fixture required")
    return d
