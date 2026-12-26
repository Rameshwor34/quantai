"""Bounded independent synthetic venue/session frames and order status schema."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.paper_export_audit.model import parse_event
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_BYTES=512*1024
MAX_FRAMES=512
MAX_SEQUENCE=256
FIELDS={"schema","mode","venues","watermark_max_age_seconds","frames","cutoff_wire_sequence"}
COMMON={"wire_sequence","observed_at","kind"}
KINDS={"status":{"venue","epoch","event"},"recover":{"venue","epoch","events"},
       "watermark":{"venue","epoch","through_sequence","source_at"},
       "review":{"source_venue","target_venue","intent_id"}}


def event(value):
    if type(value) is not dict:
        raise ValueError("synthetic status event object required")
    if value.get("kind")=="submit":
        token(value.get("intent_id"),"logical intent",identifier=True)
        parse_event({k:v for k,v in value.items() if k!="intent_id"})
    else:
        parse_event(value)
    if value["sequence"]>MAX_SEQUENCE:
        raise ValueError("venue source sequence outside bound")


def parse_fixture(data):
    exact_fields(data,FIELDS)
    choice(data["schema"],{"quantai.paper-status-reconciliation.fixture.v1"},"schema")
    choice(data["mode"],{"generated-multi-venue-review-only"},"mode")
    integer(data["watermark_max_age_seconds"],"watermark maximum age",1,3600)
    venues=data["venues"]
    if type(venues) is not list or not 2<=len(venues)<=4:
        raise ValueError("two to four explicit venue sessions required")
    registry={}
    for v in venues:
        exact_fields(v,{"venue","epoch","initial_cash_cents","symbols"})
        token(v["venue"],"generated venue",identifier=True)
        token(v["epoch"],"source epoch",identifier=True)
        if not v["venue"].startswith("generated-") or v["venue"] in registry:
            raise ValueError("unique generated venue identity required")
        integer(v["initial_cash_cents"],"fictional cash",1,10**12)
        if (type(v["symbols"]) is not list or not 1<=len(v["symbols"])<=16
                or any(type(s) is not str for s in v["symbols"]) or v["symbols"]!=sorted(set(v["symbols"]))):
            raise ValueError("sorted unique venue instruments required")
        for s in v["symbols"]:
            token(s,"instrument",identifier=True)
        registry[v["venue"]]=v
    frames=data["frames"]
    if type(frames) is not list or not 3<=len(frames)<=MAX_FRAMES:
        raise ValueError("bounded wire tape required")
    integer(data["cutoff_wire_sequence"],"cutoff",1,len(frames)-1)
    last=None
    for i,f in enumerate(frames,1):
        if type(f) is not dict or type(f.get("kind")) is not str or f["kind"] not in KINDS:
            raise ValueError("unknown generated frame")
        kind=f["kind"]
        exact_fields(f,COMMON|KINDS[kind])
        if type(f["wire_sequence"]) is not int or f["wire_sequence"]!=i:
            raise ValueError("wire sequence must be explicit contiguous")
        at=clock(f["observed_at"])[0]
        if last is not None and at<last:
            raise ValueError("wire observation clock reversed")
        last=at
        if kind=="review":
            if f["source_venue"] not in registry or f["target_venue"] not in registry or f["source_venue"]==f["target_venue"]:
                raise ValueError("independent review venues required")
            token(f["intent_id"],"logical intent",identifier=True)
        else:
            if f["venue"] not in registry:
                raise ValueError("unknown venue")
            token(f["epoch"],"reported epoch",identifier=True)
            if kind=="status":
                event(f["event"])
            elif kind=="recover":
                if type(f["events"]) is not list or not 1<=len(f["events"])<=32:
                    raise ValueError("bounded recovery batch required")
                for e in f["events"]:
                    event(e)
            else:
                integer(f["through_sequence"],"watermark through",0,MAX_SEQUENCE)
                clock(f["source_at"])
    return data


def load_fixture(path:Path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("fixture independent SHA-256 differs")
    data=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(data)+b"\n":
        raise ValueError("fixture must be exact canonical")
    return data
