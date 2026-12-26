"""Strict local generated collateral allocation, mark and direct FX semantics."""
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


def parse_fixture(d):
    exact_fields(d,{"schema","mode","borrow_fixture_file_sha256","borrow_receipt_sha256","currency_minor_digits",
                    "max_mark_age_seconds","max_fx_age_seconds","pools","assets","observations","reviews"})
    choice(d["schema"],{"quantai.generated-collateral-haircut.fixture.v1"},"schema")
    choice(d["mode"],{"generated-isolated-collateral-review-only"},"mode")
    pin(d["borrow_fixture_file_sha256"])
    pin(d["borrow_receipt_sha256"])
    currencies=d["currency_minor_digits"]
    exact_fields(currencies,{"USD","EUR","JPY"})
    if currencies!={"USD":2,"EUR":2,"JPY":0} or any(type(v) is not int for v in currencies.values()):
        raise ValueError("explicit generated minor unit conventions required")
    for k in ("max_mark_age_seconds","max_fx_age_seconds"):
        bounded_int(d[k],k,1,3600)
    pools=d["pools"]
    if type(pools) is not list or not 2<=len(pools)<=4:
        raise ValueError("bounded isolated collateral pools required")
    names=set()
    borrow_count=0
    for p in pools:
        exact_fields(p,{"id","requirement_kind","fixed_requirement_usd_cents"})
        identifier(p["id"])
        if p["id"] in names:
            raise ValueError("duplicate isolated collateral pool")
        names.add(p["id"])
        choice(p["requirement_kind"],{"borrow_review","fixed_generated"},"requirement kind")
        if p["requirement_kind"]=="borrow_review":
            borrow_count+=1
            if p["fixed_requirement_usd_cents"] is not None:
                raise ValueError("borrow requirement comes only from pinned source")
        else:
            bounded_int(p["fixed_requirement_usd_cents"],"fictional fixed requirement",1,10**12)
    if borrow_count!=1:
        raise ValueError("exactly one borrow-derived pool required")
    assets=d["assets"]
    if type(assets) is not list or not 1<=len(assets)<=16:
        raise ValueError("bounded explicitly allocated assets required")
    ids=set()
    posted=0
    for a in assets:
        exact_fields(a,{"id","pool","kind","currency","units","mark_symbol","eligible","haircut_bps","observed_at"})
        identifier(a["id"])
        if a["id"] in ids or a["pool"] not in names:
            raise ValueError("duplicate asset allocation or unknown pool")
        ids.add(a["id"])
        choice(a["kind"],{"borrow_posted_cash","cash_minor","security_units"},"asset kind")
        choice(a["currency"],set(currencies),"currency")
        if type(a["eligible"]) is not bool:
            raise ValueError("explicit eligibility Boolean required")
        bounded_int(a["haircut_bps"],"fictional haircut",0,10000)
        clock(a["observed_at"])
        if a["kind"]=="borrow_posted_cash":
            posted+=1
            if (a["currency"]!="USD" or a["units"] is not None or a["mark_symbol"] is not None
                    or a["pool"]!=next(p["id"] for p in pools if p["requirement_kind"]=="borrow_review")):
                raise ValueError("posted cash only from matching borrow pool")
        else:
            bounded_int(a["units"],"cash minor or whole security units",1,100000000)
            if a["kind"]=="security_units":
                identifier(a["mark_symbol"])
            elif a["mark_symbol"] is not None:
                raise ValueError("cash has no security mark")
    if posted!=1:
        raise ValueError("borrow posted cash allocated once")
    rows=d["observations"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded generated market evidence required")
    prev=None
    for r in rows:
        basic={"id","kind","source_at","observed_at"}
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in {"mark","fx"}:
            raise ValueError("unsupported evidence kind")
        if r["kind"]=="mark":
            exact_fields(r,basic|{"symbol","currency","bid_minor_per_unit"})
            identifier(r["symbol"])
            choice(r["currency"],set(currencies),"mark currency")
            bounded_int(r["bid_minor_per_unit"],"generated mark minor per unit",1,100000000)
        else:
            exact_fields(r,basic|{"local_currency","base_currency","bid_numerator","bid_denominator"})
            choice(r["local_currency"],{"EUR","JPY"},"direct local currency")
            choice(r["base_currency"],{"USD"},"direct base currency")
            bounded_int(r["bid_numerator"],"direct FX numerator",1,100000000)
            bounded_int(r["bid_denominator"],"direct FX denominator",1,100000000)
        identifier(r["id"])
        observed=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>observed or (prev is not None and observed<prev):
            raise ValueError("source/observation chronology invalid")
        prev=observed
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=32:
        raise ValueError("bounded review windows required")
    prev=None
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","borrow_review_id","pool_coverage"})
        identifier(w["id"])
        identifier(w["borrow_review_id"])
        at=clock(w["at"])[0]
        if w["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review chronology or identity invalid")
        prev=at
        ids.add(w["id"])
        exact_fields(w["pool_coverage"],names)
        for v in w["pool_coverage"].values():
            choice(v,{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated collateral file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical collateral fixture required")
    return d
