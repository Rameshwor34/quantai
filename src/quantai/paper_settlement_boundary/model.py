"""Bounded local settlement scope, declared calendar and explicit receipt clocks."""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

from quantai.forward_paper.model import pin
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


def day(v):
    if type(v) is not str:
        raise ValueError("canonical generated calendar date required")
    d=date.fromisoformat(v)
    if d.isoformat()!=v:
        raise ValueError("canonical generated calendar date required")
    return d


def parse_fixture(d):
    exact_fields(d,{"schema","mode","fee_source_file_sha256","fee_source_receipt_sha256","action_source_file_sha256",
                    "action_source_receipt_sha256","calendars","obligations","settlement_observations","reviews"})
    choice(d["schema"],{"quantai.generated-settlement-boundary.fixture.v1"},"schema")
    choice(d["mode"],{"generated-explicit-cash-settlement-review-only"},"mode")
    for k in ("fee_source_file_sha256","fee_source_receipt_sha256","action_source_file_sha256","action_source_receipt_sha256"):
        pin(d[k])
    c=d["calendars"]
    if type(c) is not list or not 2<=len(c)<=4:
        raise ValueError("bounded generated market calendars required")
    symbols=set()
    markets=set()
    for m in c:
        exact_fields(m,{"symbol","market","session_lag","sessions"})
        identifier(m["symbol"])
        identifier(m["market"])
        if not m["market"].startswith("generated-") or m["market"] in markets or m["symbol"] in symbols:
            raise ValueError("unique fictional market/symbol calendars required")
        symbols.add(m["symbol"])
        markets.add(m["market"])
        bounded_int(m["session_lag"],"declared session lag",1,5)
        days=m["sessions"]
        if type(days) is not list or not 2<=len(days)<=31:
            raise ValueError("bounded explicit daily session coverage required")
        prev=None
        for row in days:
            exact_fields(row,{"date","open"})
            dt=day(row["date"])
            if type(row["open"]) is not bool or (prev is not None and dt!=prev+timedelta(days=1)):
                raise ValueError("calendar must declare every consecutive UTC date")
            prev=dt
    o=d["obligations"]
    if type(o) is not list or not 1<=len(o)<=128:
        raise ValueError("bounded stated fill obligations required")
    for i,r in enumerate(o,1):
        exact_fields(r,{"fill_ordinal","market","due_date"})
        if type(r["fill_ordinal"]) is not int or r["fill_ordinal"]!=i or r["market"] not in markets:
            raise ValueError("explicit ordered obligation identity and market required")
        day(r["due_date"])
    obs=d["settlement_observations"]
    if type(obs) is not list or not 1<=len(obs)<=256:
        raise ValueError("bounded generated settlement receipts required")
    last=None
    for r in obs:
        exact_fields(r,{"id","fill_ordinal","status","symbol","side","source_at","observed_at","units","cash_delta_cents"})
        identifier(r["id"])
        bounded_int(r["fill_ordinal"],"fill ordinal",1,len(o))
        choice(r["status"],{"failed","settled"},"explicit settlement status")
        choice(r["side"],{"buy","sell"},"side")
        if r["symbol"] not in symbols:
            raise ValueError("unknown settlement symbol")
        observed=clock(r["observed_at"])[0]
        if (last is not None and observed<last) or clock(r["source_at"])[0]>observed:
            raise ValueError("settlement observation/source clock invalid")
        last=observed
        bounded_int(r["units"],"source observed units",0,100000)
        bounded_int(r["cash_delta_cents"],"source observed signed cents",-10**12,10**12)
        if r["status"]=="failed" and (r["units"]!=0 or r["cash_delta_cents"]!=0):
            raise ValueError("failed settlement must not report cash/units transfer")
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded generated review windows required")
    last=None
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","settlement_coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or (last is not None and at<=last):
            raise ValueError("review chronology or identity invalid")
        last=at
        ids.add(w["id"])
        choice(w["settlement_coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated source pin differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical settlement fixture required")
    return d
