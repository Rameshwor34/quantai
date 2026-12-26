"""Strict generated fictional venue-status and execution-claim tape."""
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
COMMON={"ordinal","kind","scope","id","source_at","observed_at"}
FIELDS={"status":{"sequence","state"},"claim":{"units"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","scopes","events","reviews"})
    choice(d["schema"],{"quantai.generated-market-state-evidence.fixture.v1"},"schema")
    choice(d["mode"],{"generated-status-and-claims-only"},"mode")
    scopes=d["scopes"]
    if type(scopes) is not list or not 1<=len(scopes)<=16:
        raise ValueError("bounded declared status scopes required")
    names=set()
    identities=set()
    for s in scopes:
        exact_fields(s,{"id","venue","symbol","status_max_age_seconds"})
        for k in ("id","venue","symbol"):
            identifier(s[k])
        pair=(s["venue"],s["symbol"])
        if s["id"] in names or pair in identities or not s["venue"].startswith("generated-"):
            raise ValueError("unique generated venue/symbol scope required")
        names.add(s["id"])
        identities.add(pair)
        bounded_int(s["status_max_age_seconds"],"status age",1,86400)
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded observation tape required")
    prev=-1
    for i,r in enumerate(events,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported claim or state observation")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observation ordinal required")
        identifier(r["id"])
        identifier(r["scope"])
        if r["scope"] not in names:
            raise ValueError("unknown venue/symbol scope")
        obs=clock(r["observed_at"])[0]
        at=clock(r["source_at"])[0]
        if obs<prev or at>obs:
            raise ValueError("source/observation time invalid")
        prev=obs
        if r["kind"]=="status":
            bounded_int(r["sequence"],"declared status sequence",1,128)
            choice(r["state"],{"continuous_open","halted","auction_only","closed","unsupported"},"state")
        else:
            bounded_int(r["units"],"claimed units",1,1000000)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded review clocks required")
    prev=-1
    cut_prev=0
    review_names=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(events))
        at=clock(w["at"])[0]
        if (w["id"] in review_names or cut<cut_prev or at<=prev
                or clock(events[cut-1]["observed_at"])[0]>at
                or (cut<len(events) and clock(events[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must include entire observed prefix")
        exact_fields(w["coverage"],names)
        for state in w["coverage"].values():
            choice(state,{"complete_generated_scope","partial_generated_scope"},"scope coverage")
        review_names.add(w["id"])
        prev=at
        cut_prev=cut
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated market-state fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    return d
