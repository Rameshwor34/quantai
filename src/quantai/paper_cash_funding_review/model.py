"""Bounded generated independent cash-outflow claims and explicit review coverage."""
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

MAX_BYTES=128*1024


def parse_fixture(d):
    exact_fields(d,{"schema","mode","settlement_fixture_file_sha256","settlement_receipt_sha256",
                    "fee_fixture_file_sha256","action_fixture_file_sha256","fictional_cash_buffer_cents","events","reviews"})
    choice(d["schema"],{"quantai.generated-cash-funding-review.fixture.v1"},"schema")
    choice(d["mode"],{"generated-supplied-cash-outflow-review-only"},"mode")
    for k in ("settlement_fixture_file_sha256","settlement_receipt_sha256","fee_fixture_file_sha256","action_fixture_file_sha256"):
        pin(d[k])
    bounded_int(d["fictional_cash_buffer_cents"],"fictional buffer",0,10**12)
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded generated outflow claims required")
    prev=None
    for r in events:
        exact_fields(r,{"id","request_id","kind","amount_cents","source_at","observed_at"})
        identifier(r["id"])
        identifier(r["request_id"])
        choice(r["kind"],{"request","hold","release","reject","debit","unknown_status"},"generated claim kind")
        bounded_int(r["amount_cents"],"whole USD cents",1,10**12)
        at=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>at or (prev is not None and at<prev):
            raise ValueError("source or observation clock invalid")
        prev=at
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded explicit review windows required")
    prev=None
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","settlement_review_id","outflow_coverage"})
        identifier(w["id"])
        identifier(w["settlement_review_id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review identity or chronology invalid")
        prev=at
        ids.add(w["id"])
        choice(w["outflow_coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent outflow source file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated cash-outflow fixture required")
    return d
