"""Bounded independent generated price bracket observations and explicit clocks."""
from __future__ import annotations

import hashlib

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
SOURCE_KEYS={"valuation","funding","settlement","fee","action"}
BASIS="generated-fixed-trade-units-not-corporate-action-ledger"


def parse_fixture(d):
    exact_fields(d,{"schema","mode","price_basis","source_files","valuation_receipt_sha256","instruments",
                    "max_bracket_age_seconds","fictional_cash_limit_bps","fictional_position_limit_bps","brackets","reviews"})
    choice(d["schema"],{"quantai.generated-pending-mark-brackets.fixture.v1"},"schema")
    choice(d["mode"],{"generated-rectangular-accounting-sensitivity-only"},"mode")
    choice(d["price_basis"],{BASIS},"price basis")
    exact_fields(d["source_files"],SOURCE_KEYS)
    pin(d["valuation_receipt_sha256"])
    for v in d["source_files"].values():
        pin(v)
    bounded_int(d["max_bracket_age_seconds"],"bracket age",1,86400)
    for k in ("fictional_cash_limit_bps","fictional_position_limit_bps"):
        bounded_int(d[k],k,1,10000)
    instruments=d["instruments"]
    if type(instruments) is not list or not 1<=len(instruments)<=8:
        raise ValueError("bounded instrument rectangle required")
    for k in instruments:
        identifier(k)
    if instruments!=sorted(set(instruments)):
        raise ValueError("sorted unique instruments required")
    rows=d["brackets"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("bounded generated brackets required")
    prev=None
    for r in rows:
        exact_fields(r,{"id","symbol","source_at","observed_at","price_basis","currency","low_unit_cents","high_unit_cents"})
        identifier(r["id"])
        if r["symbol"] not in instruments:
            raise ValueError("unknown generated instrument")
        choice(r["price_basis"],{BASIS},"bracket basis")
        choice(r["currency"],{"USD"},"currency")
        lo=bounded_int(r["low_unit_cents"],"lower bracket",1,1000000)
        bounded_int(r["high_unit_cents"],"upper bracket",lo,1000000)
        at=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>at or (prev is not None and at<prev):
            raise ValueError("bracket observation/source clock invalid")
        prev=at
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded review windows required")
    ids=set()
    prev=None
    for w in reviews:
        exact_fields(w,{"id","at","valuation_review_id","bracket_scope"})
        identifier(w["id"])
        identifier(w["valuation_review_id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review identity/clock invalid")
        ids.add(w["id"])
        prev=at
        choice(w["bracket_scope"],{"complete_generated_scope","partial_generated_scope"},"scope")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated bracket file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical bracket fixture required")
    return d
