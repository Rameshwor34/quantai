"""Strict fictional valuation basis, separate status/mark clocks and source pins."""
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
FILE_KEYS={"funding","settlement","fee","action"}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","price_basis","source_files","expected_receipts","instruments",
                    "max_mark_age_seconds","max_status_age_seconds","fictional_cash_concentration_limit_bps",
                    "fictional_single_position_limit_bps","observations","reviews"})
    choice(d["schema"],{"quantai.generated-post-outflow-valuation.fixture.v1"},"schema")
    choice(d["mode"],{"generated-matched-accounting-valuation-only"},"mode")
    choice(d["price_basis"],{"generated-fixed-trade-units-not-corporate-action-ledger"},"price basis")
    exact_fields(d["source_files"],FILE_KEYS)
    exact_fields(d["expected_receipts"],{"funding","settlement"})
    for v in (*d["source_files"].values(),*d["expected_receipts"].values()):
        pin(v)
    for k in ("max_mark_age_seconds","max_status_age_seconds"):
        bounded_int(d[k],k,1,86400)
    for k in ("fictional_cash_concentration_limit_bps","fictional_single_position_limit_bps"):
        bounded_int(d[k],k,1,10000)
    instruments=d["instruments"]
    if type(instruments) is not list or not 1<=len(instruments)<=8:
        raise ValueError("bounded explicit generated instruments required")
    for s in instruments:
        identifier(s)
    if instruments!=sorted(set(instruments)):
        raise ValueError("sorted unique instruments required")
    rows=d["observations"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("bounded generated observation tape required")
    prev=None
    for r in rows:
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in {"mark","status"}:
            raise ValueError("unsupported evidence kind")
        common={"kind","id","symbol","source_at","observed_at"}
        if r["kind"]=="mark":
            exact_fields(r,common|{"bid_unit_cents","currency","price_basis"})
            bounded_int(r["bid_unit_cents"],"bid cents per source unit",1,1000000)
            choice(r["currency"],{"USD"},"currency")
            choice(r["price_basis"],{d["price_basis"]},"mark basis")
        else:
            exact_fields(r,common|{"valuation_status"})
            choice(r["valuation_status"],{"supported_mark_basis","unsupported_basis","unknown"},"valuation status")
        identifier(r["id"])
        if r["symbol"] not in instruments:
            raise ValueError("unknown generated instrument")
        at=clock(r["observed_at"])[0]
        if clock(r["source_at"])[0]>at or (prev is not None and at<prev):
            raise ValueError("source/observation chronology invalid")
        prev=at
    windows=d["reviews"]
    if type(windows) is not list or not 1<=len(windows)<=32:
        raise ValueError("bounded review windows required")
    prev=None
    ids=set()
    for w in windows:
        exact_fields(w,{"id","at","settlement_review_id","funding_review_id","mark_scope"})
        for k in ("id","settlement_review_id","funding_review_id"):
            identifier(w[k])
        at=clock(w["at"])[0]
        if w["id"] in ids or (prev is not None and at<=prev):
            raise ValueError("review clock/identity invalid")
        ids.add(w["id"])
        prev=at
        choice(w["mark_scope"],{"complete_generated_scope","partial_generated_scope"},"mark scope")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated valuation file differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical valuation fixture required")
    return d
