"""Bounded fictional expiry-only option disposition and settlement claims."""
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
COMMON={"ordinal","kind","contract","id","source_at","observed_at"}
FIELDS={"disposition":{"action","contracts"},"reference":{"price_minor_per_unit"},
        "settlement":{"disposition_id","currency","signed_cash_minor","signed_underlying_units"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","contracts","events","reviews"})
    choice(d["schema"],{"quantai.generated-option-expiry.fixture.v1"},"schema")
    choice(d["mode"],{"generated-static-expiry-claims-only"},"mode")
    contracts=d["contracts"]
    if type(contracts) is not list or not 1<=len(contracts)<=12:
        raise ValueError("bounded fictional option contracts required")
    by={}
    for c in contracts:
        exact_fields(c,{"id","underlying","currency","minor_units","type","settlement_mode",
                        "signed_contracts","units_per_contract","strike_minor_per_unit","expires_at","due_at"})
        identifier(c["id"])
        identifier(c["underlying"])
        if c["id"] in by or not c["id"].startswith("generated-"):
            raise ValueError("distinct generated contract required")
        by[c["id"]]=c
        choice(c["currency"],set(CURRENCIES),"currency")
        if type(c["minor_units"]) is not int or c["minor_units"]!=CURRENCIES[c["currency"]]:
            raise ValueError("currency minor units differ")
        choice(c["type"],{"call","put"},"option type")
        choice(c["settlement_mode"],{"cash","physical"},"settlement mode")
        if not bounded_int(c["signed_contracts"],"signed fixed contracts",-10000,10000):
            raise ValueError("nonzero fixed signed contract count required")
        bounded_int(c["units_per_contract"],"whole units per contract",1,100000)
        bounded_int(c["strike_minor_per_unit"],"strike minor/unit",1,10**9)
        if clock(c["expires_at"])[0]>=clock(c["due_at"])[0]:
            raise ValueError("settlement due must follow expiry")
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded generated evidence tape required")
    prev=-1
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported event kind")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observed ordinal required")
        identifier(r["id"])
        identifier(r["contract"])
        if r["contract"] not in by:
            raise ValueError("unknown contract")
        c=by[r["contract"]]
        expiry=clock(c["expires_at"])[0]
        src,obs=(clock(r[k])[0] for k in ("source_at","observed_at"))
        if src>obs or obs<prev:
            raise ValueError("invalid source and observation time")
        prev=obs
        if r["kind"] in {"reference","disposition"} and src!=expiry:
            raise ValueError("fictional expiry-only source clock differs")
        if r["kind"]=="reference":
            if c["settlement_mode"]!="cash":
                raise ValueError("physical delivery requires no reference price")
            bounded_int(r["price_minor_per_unit"],"cash reference minor/unit",0,10**9)
        elif r["kind"]=="disposition":
            action="exercise" if c["signed_contracts"]>0 else "assignment"
            choice(r["action"],{action,"expire_unexercised"},"position-compatible disposition")
            bounded_int(r["contracts"],"whole disposition contracts",1,10000)
        else:
            identifier(r["disposition_id"])
            if src<=expiry or r["currency"]!=c["currency"]:
                raise ValueError("settlement source time or currency differs")
            bounded_int(r["signed_cash_minor"],"signed cash minor",-10**19,10**19)
            bounded_int(r["signed_underlying_units"],"signed underlying units",-10**9,10**9)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded review windows required")
    prev,cut_prev=-1,0
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(rows))
        at=clock(w["at"])[0]
        if (w["id"] in ids or at<=prev or cut<cut_prev or clock(rows[cut-1]["observed_at"])[0]>at
                or (cut<len(rows) and clock(rows[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must be complete observed prefix")
        ids.add(w["id"])
        prev,cut_prev=at,cut
        exact_fields(w["coverage"],set(by))
        for status in w["coverage"].values():
            choice(status,{"complete_generated_scope","partial_generated_scope"},"scope")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated option fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    return d
