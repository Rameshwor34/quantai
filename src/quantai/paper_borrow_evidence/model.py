"""Bounded generated claim-only locate/borrow/return and collateral review schema."""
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

MAX_BYTES=128*1024
COMMON={"id","kind","source_at","observed_at"}
FIELDS={"locate":{"symbol","units","expires_at"},"borrow":{"locate_id","units"},
        "recall":{"loan_id","units"},"short_claim":{"loan_id","units","price_cents","fee_cents"},
        "cover_claim":{"loan_id","units","price_cents","fee_cents"},"return":{"loan_id","units"},
        "borrow_fee":{"loan_id","fee_cents"},"mark":{"symbol","ask_cents"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","scope_id","symbol","opening_free_cents","opening_posted_collateral_cents",
                    "fictional_collateral_ratio_bps","max_mark_age_seconds","events","reviews"})
    choice(d["schema"],{"quantai.generated-borrow-evidence.fixture.v1"},"schema")
    choice(d["mode"],{"generated-supplied-claims-review-only"},"mode")
    identifier(d["scope_id"])
    identifier(d["symbol"])
    if not d["scope_id"].startswith("generated-"):
        raise ValueError("generated scope required")
    for k in ("opening_free_cents","opening_posted_collateral_cents"):
        bounded_int(d[k],k,0,10**12)
    bounded_int(d["fictional_collateral_ratio_bps"],"fictional ratio",1,100000)
    bounded_int(d["max_mark_age_seconds"],"mark age",1,3600)
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded generated evidence required")
    prev=None
    for r in events:
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported untyped claim")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        identifier(r["id"])
        at=clock(r["observed_at"])[0]
        source=clock(r["source_at"])[0]
        if source>at or (prev is not None and at<prev):
            raise ValueError("observation frequency or future source invalid")
        prev=at
        for k in ("locate_id","loan_id"):
            if k in r:
                identifier(r[k])
        if "symbol" in r and r["symbol"]!=d["symbol"]:
            raise ValueError("source symbol differs from generated scope")
        if "units" in r:
            bounded_int(r["units"],"whole units",1,100000)
        for k in ("price_cents","ask_cents"):
            if k in r:
                bounded_int(r[k],k,1,1000000)
        if "fee_cents" in r:
            bounded_int(r["fee_cents"],"explicit fee cents",0,1000000)
        if r["kind"]=="locate" and clock(r["expires_at"])[0]<=source:
            raise ValueError("locate expiry must be after source issuance")
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded generated review windows required")
    prev=None
    ids=set()
    for r in reviews:
        exact_fields(r,{"id","at","claim_coverage","borrow_fee_coverage"})
        identifier(r["id"])
        at=clock(r["at"])[0]
        if r["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review identities/clocks must increase")
        prev=at
        ids.add(r["id"])
        for k in ("claim_coverage","borrow_fee_coverage"):
            choice(r[k],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated claim file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated claim fixture required")
    return d
