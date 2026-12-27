"""Strict generated supplied lifecycle, identity and source/observation clock tape."""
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
COMMON={"ordinal","id","kind","source_at","observed_at"}
FIELDS={"root_submit":{"order_id","symbol","side","units"},"root_ack":{"order_id"},
        "fill":{"order_id","units"},"replace_intent":{"order_id","successor_id","units"},
        "replace_reject":{"intent_id"},"cancel_confirm":{"order_id","residual_units"},
        "successor_ack":{"intent_id","successor_id","units"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","events","reviews"})
    choice(d["schema"],{"quantai.generated-replace-lineage.fixture.v1"},"schema")
    choice(d["mode"],{"generated-supplied-nonatomic-cancel-replace-review-only"},"mode")
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("bounded generated event tape required")
    last=None
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported generated event kind")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("explicit contiguous local ordinal required")
        identifier(r["id"])
        for k in ("order_id","successor_id","intent_id","symbol"):
            if k in r:
                identifier(r[k])
        if "side" in r:
            choice(r["side"],{"buy","sell"},"fictional side")
        if "units" in r:
            bounded_int(r["units"],"whole units",1,100000)
        if "residual_units" in r:
            bounded_int(r["residual_units"],"explicit terminal residual units",0,100000)
        at=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>at or (last is not None and at<last):
            raise ValueError("event observation/source clock invalid")
        last=at
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded explicit review windows required")
    prev=0
    names=set()
    for w in reviews:
        exact_fields(w,{"id","through_ordinal","at","coverage"})
        identifier(w["id"])
        i=bounded_int(w["through_ordinal"],"review ordinal",1,len(rows))
        at=clock(w["at"])[0]
        # A time-only review is the entire observed prefix through this instant.
        # A same-clock omitted row cannot be hidden behind a local ordinal.
        if (i<=prev or w["id"] in names or clock(rows[i-1]["observed_at"])[0]>at
                or (i<len(rows) and clock(rows[i]["observed_at"])[0]<=at)):
            raise ValueError("review cut omits prior available observation or has invalid chronology")
        prev=i
        names.add(w["id"])
        choice(w["coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated lineage fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated lineage fixture required")
    return d
