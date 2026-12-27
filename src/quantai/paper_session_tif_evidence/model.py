"""Bounded fictional session schedule and supplied time-in-force event tape."""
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
COMMON={"ordinal","id","kind","order_id","source_at","observed_at"}
FIELDS={"submit":{"venue","symbol","units","tif"},"ack":{"session_id","immediate_deadline_at"},
        "fill":{"units","session_id"},"terminal":{"reason","residual_units"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","sessions","events","reviews"})
    choice(d["schema"],{"quantai.generated-session-tif-evidence.fixture.v1"},"schema")
    choice(d["mode"],{"generated-supplied-session-claims-only"},"mode")
    sessions=d["sessions"]
    if type(sessions) is not list or not 2<=len(sessions)<=32:
        raise ValueError("bounded explicit fictional sessions required")
    ids=set()
    last={}
    venues=set()
    for s in sessions:
        exact_fields(s,{"id","venue","open_at","close_at"})
        identifier(s["id"])
        identifier(s["venue"])
        lo,hi=(clock(s[k])[0] for k in ("open_at","close_at"))
        if (s["id"] in ids or not s["venue"].startswith("generated-") or lo>=hi
                or (s["venue"] in last and lo<last[s["venue"]])):
            raise ValueError("unique ordered nonoverlapping fictional sessions required")
        ids.add(s["id"])
        venues.add(s["venue"])
        last[s["venue"]]=hi
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("bounded generated event tape required")
    prev=None
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported generated event")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("explicit contiguous local ordinal required")
        identifier(r["id"])
        identifier(r["order_id"])
        at=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>at or (prev is not None and at<prev):
            raise ValueError("source/observation clock invalid")
        prev=at
        if r["kind"]=="submit":
            if r["venue"] not in venues:
                raise ValueError("undeclared fictional venue")
            identifier(r["symbol"])
            choice(r["tif"],{"DAY","GTC","IOC","FOK"},"fictional TIF")
        if "units" in r:
            bounded_int(r["units"],"whole units",1,100000)
        if "session_id" in r and r["session_id"] not in ids:
            raise ValueError("undeclared session identity")
        if r["kind"]=="ack" and r["immediate_deadline_at"] is not None:
            clock(r["immediate_deadline_at"])
        if r["kind"]=="terminal":
            choice(r["reason"],{"day_expired","immediate_done","explicit_cancel"},"explicit terminal reason")
            bounded_int(r["residual_units"],"explicit terminal residual",0,100000)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded review windows required")
    prev_at=None
    prev_i=0
    names=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        i=bounded_int(w["through_ordinal"],"review ordinal",1,len(rows))
        at=clock(w["at"])[0]
        # A time-only review is the entire observed prefix through this instant.
        # A same-clock omitted row cannot be hidden behind a local ordinal.
        if (w["id"] in names or i<prev_i or (prev_at is not None and at<=prev_at)
                or clock(rows[i-1]["observed_at"])[0]>at
                or (i<len(rows) and clock(rows[i]["observed_at"])[0]<=at)):
            raise ValueError("review cut or clock invalid")
        names.add(w["id"])
        prev_at=at
        prev_i=i
        choice(w["coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated session fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated session fixture required")
    return d
