"""Bounded generated notices/payments with explicit asynchronous clocks."""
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
COMMON={"id","kind","observed_at"}
FIELDS={"split":{"symbol","announced_at","effective_at","numerator","denominator"},
        "dividend":{"symbol","announced_at","record_at","scheduled_pay_at","cents_per_unit"},
        "unknown_action":{"symbol","announced_at","effective_at"},
        "cash_in_lieu":{"action_id","paid_at","fraction_numerator","fraction_denominator","amount_cents"},
        "dividend_payment":{"action_id","paid_at","amount_cents"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","source_fee_fixture_sha256","source_fee_receipt_sha256","opening","events","reviews"})
    choice(d["schema"],{"quantai.generated-action-entitlement.fixture.v1"},"schema")
    choice(d["mode"],{"generated-only-post-trade-entitlement-review"},"mode")
    pin(d["source_fee_fixture_sha256"])
    pin(d["source_fee_receipt_sha256"])
    o=d["opening"]
    exact_fields(o,{"at","declared_settlement_scope","cash_cents","units"})
    choice(o["declared_settlement_scope"],{"generated-assumption-only"},"opening scope")
    start=clock(o["at"])[0]
    bounded_int(o["cash_cents"],"fictional opening cash",0,10**12)
    if type(o["units"]) is not dict or not 1<=len(o["units"])<=8:
        raise ValueError("bounded opening units required")
    for k,v in o["units"].items():
        identifier(k)
        bounded_int(v,"opening units",0,100000)
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded generated notice tape required")
    last=start
    for e in events:
        if type(e) is not dict or type(e.get("kind")) is not str or e["kind"] not in FIELDS:
            raise ValueError("unsupported untyped generated event")
        kind=e["kind"]
        exact_fields(e,COMMON|FIELDS[kind])
        identifier(e["id"])
        observed=clock(e["observed_at"])[0]
        if observed<last:
            raise ValueError("observation clock reversed")
        last=observed
        if kind in {"split","dividend","unknown_action"}:
            if e["symbol"] not in o["units"]:
                raise ValueError("unknown generated symbol")
            announced=clock(e["announced_at"])[0]
            effective=clock(e["record_at"] if kind=="dividend" else e["effective_at"])[0]
            if announced>observed or announced>effective or effective<=start:
                raise ValueError("action announcement/effective/opening chronology invalid")
            if kind=="split":
                for k in ("numerator","denominator"):
                    bounded_int(e[k],k,1,100)
            elif kind=="dividend":
                bounded_int(e["cents_per_unit"],"declared cents per unit",1,100000)
                if clock(e["scheduled_pay_at"])[0]<effective:
                    raise ValueError("scheduled pay before record")
        else:
            identifier(e["action_id"])
            if not start<clock(e["paid_at"])[0]<=observed:
                raise ValueError("payment clock not observable")
            bounded_int(e["amount_cents"],"explicit payment amount",0,10**12)
            if kind=="cash_in_lieu":
                n=bounded_int(e["fraction_numerator"],"fraction numerator",1,100000)
                den=bounded_int(e["fraction_denominator"],"fraction denominator",1,100000)
                if n>=den:
                    raise ValueError("fractional right must be less than one whole unit")
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded generated reviews required")
    last=start-1
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","action_coverage","payment_coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        if at<=last or at<start or w["id"] in ids:
            raise ValueError("review chronology or identity invalid")
        ids.add(w["id"])
        last=at
        for k in ("action_coverage","payment_coverage"):
            choice(w[k],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated notice file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    return d
