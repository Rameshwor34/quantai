"""Explicit generated correction claims with independently bound original evidence."""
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
SOURCES={"funding","settlement","fee","action"}
TYPES={"reverse","rebook","unsupported_notice"}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","source_files","expected_receipts","original_review_id","original_review_at",
                    "correction_observations","reviews"})
    choice(d["schema"],{"quantai.generated-settlement-revisions.fixture.v1"},"schema")
    choice(d["mode"],{"generated-explicit-full-reversal-rebook-only"},"mode")
    exact_fields(d["source_files"],SOURCES)
    exact_fields(d["expected_receipts"],{"funding","settlement"})
    for v in (*d["source_files"].values(),*d["expected_receipts"].values()):
        pin(v)
    identifier(d["original_review_id"])
    base=clock(d["original_review_at"])[0]
    rows=d["correction_observations"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded generated correction observations required")
    prev=base
    for r in rows:
        exact_fields(r,{"id","kind","original_settlement_id","fill_ordinal","symbol","source_at","observed_at",
                        "cash_delta_cents","signed_units_delta","reversal_id"})
        identifier(r["id"])
        identifier(r["original_settlement_id"])
        identifier(r["symbol"])
        choice(r["kind"],TYPES,"generated correction type")
        bounded_int(r["fill_ordinal"],"original fill ordinal",1,128)
        bounded_int(r["cash_delta_cents"],"explicit signed cash cents",-10**12,10**12)
        bounded_int(r["signed_units_delta"],"explicit signed whole unit delta",-100000,100000)
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        if not base<source<=observed or observed<prev:
            raise ValueError("correction source/observation chronology invalid")
        prev=observed
        if r["kind"]=="rebook":
            identifier(r["reversal_id"])
        elif r["reversal_id"] is not None:
            raise ValueError("only explicit rebook may cite reversal")
        if r["kind"]=="unsupported_notice" and (r["cash_delta_cents"] or r["signed_units_delta"]):
            raise ValueError("unsupported notice cannot carry usable accounting effects")
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded generated revision reviews required")
    prev=base
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","correction_coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or at<=prev:
            raise ValueError("revision review clock or identity invalid")
        prev=at
        ids.add(w["id"])
        choice(w["correction_coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent correction file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical correction fixture required")
    return d
