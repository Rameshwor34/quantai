"""Strict fictional oriented quote, conversion obligation and explicit settlement legs."""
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
COMMON={"id","kind","source_at","observed_at"}
FIELDS={"quote":{"from_currency","to_currency","rate_numerator","rate_denominator","expires_at"},
        "conversion_claim":{"quote_id","from_currency","to_currency","source_principal_minor","destination_principal_minor","source_fee_minor"},
        "settlement_claim":{"conversion_id","leg","currency","signed_minor_delta","status"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","currency_minor_digits","opening_balances_minor","events","reviews"})
    choice(d["schema"],{"quantai.generated-fx-cash-settlement.fixture.v1"},"schema")
    choice(d["mode"],{"generated-supplied-fx-obligations-two-leg-review-only"},"mode")
    digits=d["currency_minor_digits"]
    exact_fields(digits,{"USD","EUR","JPY"})
    if digits!={"USD":2,"EUR":2,"JPY":0} or any(type(v) is not int for v in digits.values()):
        raise ValueError("explicit generated currency minor conventions required")
    exact_fields(d["opening_balances_minor"],digits)
    for v in d["opening_balances_minor"].values():
        bounded_int(v,"fictional opening balance",0,10**12)
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("bounded fictional source events required")
    prev=None
    for r in rows:
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported supplied FX claim")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        identifier(r["id"])
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        if source>observed or (prev is not None and observed<prev):
            raise ValueError("source/observation clock invalid")
        prev=observed
        if r["kind"] in {"quote","conversion_claim"}:
            choice(r["from_currency"],set(digits),"source currency")
            choice(r["to_currency"],set(digits),"destination currency")
            if r["from_currency"]==r["to_currency"]:
                raise ValueError("distinct oriented currencies required")
        if r["kind"]=="quote":
            bounded_int(r["rate_numerator"],"oriented rate numerator",1,1000000)
            bounded_int(r["rate_denominator"],"oriented rate denominator",1,1000000)
            if clock(r["expires_at"])[0]<=source:
                raise ValueError("quote expiry after source required")
        elif r["kind"]=="conversion_claim":
            identifier(r["quote_id"])
            for k in ("source_principal_minor","destination_principal_minor"):
                bounded_int(r[k],k,1,10**10)
            bounded_int(r["source_fee_minor"],"explicit source currency fee",0,10**10)
        else:
            identifier(r["conversion_id"])
            choice(r["leg"],{"source_debit","destination_credit"},"leg")
            choice(r["currency"],set(digits),"settlement currency")
            choice(r["status"],{"settled","failed"},"explicit settlement claim status")
            bounded_int(r["signed_minor_delta"],"explicit signed local minor delta",-10**12,10**12)
            if r["status"]=="failed" and r["signed_minor_delta"]!=0:
                raise ValueError("failed leg cannot claim transfer")
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded generated review windows required")
    prev=None
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review clock or identity invalid")
        prev=at
        ids.add(w["id"])
        choice(w["coverage"],{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated FX claim source differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical FX claim fixture required")
    return d
