"""Strict local declared exposure rules and generated currency-ledger evidence."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.paper_status_reconciliation.model import event
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_BYTES=512*1024
FIELDS={"schema","mode","status_fixture_file_sha256","status_receipt_sha256","currencies",
        "venue_policies","local_ledgers","marks","assessments","mark_max_age_seconds"}


def normalize_minor(row):
    """Translate field names only for unit-agnostic integer ledger arithmetic."""
    out={k:v for k,v in row.items() if k!="observed_at"}
    for key in ("limit","price","gross","fee"):
        name=key+"_minor"
        if name in out:
            out[key+"_cents"]=out.pop(name)
    event(out)
    return out


def parse_plan(p):
    exact_fields(p,FIELDS)
    choice(p["schema"],{"quantai.cross-venue-exposure.plan.v1"},"schema")
    choice(p["mode"],{"generated-reconciliation-only"},"mode")
    pin(p["status_fixture_file_sha256"])
    pin(p["status_receipt_sha256"])
    integer(p["mark_max_age_seconds"],"mark age",1,3600)
    currencies=p["currencies"]
    if type(currencies) is not list or not 2<=len(currencies)<=8:
        raise ValueError("explicit multiple currencies required")
    units={}
    for c in currencies:
        exact_fields(c,{"currency","minor_digits","gross_limit_minor","reservation_limit_minor"})
        choice(c["currency"],{"USD","JPY","EUR","GBP","CHF","CAD","AUD"},"currency")
        if c["currency"] in units:
            raise ValueError("duplicate currency")
        integer(c["minor_digits"],"minor digits",0,3)
        if c["minor_digits"]!=(0 if c["currency"]=="JPY" else 2):
            raise ValueError("currency minor unit metadata mismatch")
        integer(c["gross_limit_minor"],"currency gross limit",1,10**12)
        integer(c["reservation_limit_minor"],"currency reservation limit",1,10**12)
        units[c["currency"]]=c
    policies=p["venue_policies"]
    if type(policies) is not list or not 3<=len(policies)<=8:
        raise ValueError("bounded venue policy list required")
    registry={}
    for v in policies:
        exact_fields(v,{"venue","currency","gross_limit_minor","reservation_limit_minor","symbol_limits"})
        token(v["venue"],"generated venue",identifier=True)
        if v["venue"] in registry or not v["venue"].startswith("generated-") or v["currency"] not in units:
            raise ValueError("unknown or duplicate venue/currency")
        for k in ("gross_limit_minor","reservation_limit_minor"):
            integer(v[k],k,1,10**12)
        if type(v["symbol_limits"]) is not list or not 1<=len(v["symbol_limits"])<=16:
            raise ValueError("bounded explicit symbol limits required")
        symbols=set()
        for s in v["symbol_limits"]:
            exact_fields(s,{"symbol","source","authorized_buy_lots","authorized_sell_lots","buy_limit_minor","fee_cap_minor_per_lot"})
            token(s["symbol"],"symbol",identifier=True)
            token(s["source"],"generated mark source",identifier=True)
            if s["symbol"] in symbols or not s["source"].startswith("generated-"):
                raise ValueError("unique symbol/source required")
            symbols.add(s["symbol"])
            for k in ("authorized_buy_lots","authorized_sell_lots","fee_cap_minor_per_lot"):
                integer(s[k],k,0,10**6)
            integer(s["buy_limit_minor"],"buy limit",1,10**6)
        registry[v["venue"]]=v
    local=p["local_ledgers"]
    if type(local) is not list or not 1<=len(local)<=4:
        raise ValueError("independent local currency ledger required")
    seen=set()
    for v in local:
        exact_fields(v,{"venue","currency","initial_cash_minor","symbols","events","watermarks","expected_full_ledger"})
        if v["venue"] not in registry or v["venue"] in seen or registry[v["venue"]]["currency"]!=v["currency"] or v["currency"]=="USD":
            raise ValueError("non-USD independent declared local ledger required")
        seen.add(v["venue"])
        integer(v["initial_cash_minor"],"local initial cash",1,10**12)
        if v["symbols"]!=sorted(s["symbol"] for s in registry[v["venue"]]["symbol_limits"]):
            raise ValueError("local ledger symbol policy mismatch")
        if type(v["events"]) is not list or not 1<=len(v["events"])<=128:
            raise ValueError("bounded local currency events required")
        previous=None
        previous_source=None
        for i,e in enumerate(v["events"],1):
            if "observed_at" not in e:
                raise ValueError("explicit local observation clock required")
            row=normalize_minor(e)
            at=clock(e["observed_at"])[0]
            if row["sequence"]!=i or clock(row["source_at"])[0]>at or (previous is not None and at<previous):
                raise ValueError("local source observation ordering invalid")
            source_ns=clock(row["source_at"])[0]
            if previous_source is not None and source_ns<previous_source:
                raise ValueError("local source clock reversed")
            previous_source=source_ns
            previous=at
            if any(key.endswith("_cents") for key in e):
                raise ValueError("local ledger must declare minor-unit fields, not cents")
        if type(v["watermarks"]) is not list or not 1<=len(v["watermarks"])<=32:
            raise ValueError("explicit bounded local watermarks required")
        previous=None
        for w in v["watermarks"]:
            exact_fields(w,{"through_sequence","source_at","observed_at"})
            integer(w["through_sequence"],"local watermark sequence",0,len(v["events"]))
            at=clock(w["observed_at"])[0]
            if clock(w["source_at"])[0]>at or (previous is not None and at<=previous):
                raise ValueError("local watermark order invalid")
            observed=[e for e in v["events"] if clock(e["observed_at"])[0]<=at]
            source_ns=clock(w["source_at"])[0]
            if (w["through_sequence"]!=len(observed) or any(clock(e["source_at"])[0]>source_ns for e in observed)
                    or any(clock(e["observed_at"])[0]>at and clock(e["source_at"])[0]<=source_ns for e in v["events"])):
                raise ValueError("local source watermark contradicts explicit ledger events")
            previous=at
        exact_fields(v["expected_full_ledger"],{"cash_minor","holdings_lots","fees_minor","filled_lots"})
    marks=p["marks"]
    if type(marks) is not list or not 1<=len(marks)<=128:
        raise ValueError("bounded explicit generated marks required")
    last=None
    mark_clocks={}
    for m in marks:
        exact_fields(m,{"venue","symbol","source","market_at","observed_at","minor_per_lot"})
        if m["venue"] not in registry:
            raise ValueError("mark venue unknown")
        selected=next((s for s in registry[m["venue"]]["symbol_limits"] if s["symbol"]==m["symbol"]),None)
        if selected is None or m["source"]!=selected["source"]:
            raise ValueError("mark source identity differs from policy")
        integer(m["minor_per_lot"],"mark minor per lot",1,10**6)
        at=clock(m["observed_at"])[0]
        if clock(m["market_at"])[0]>at or (last is not None and at<last):
            raise ValueError("future or reordered generated mark")
        key=(m["venue"],m["symbol"])
        prior_mark=mark_clocks.get(key)
        market=clock(m["market_at"])[0]
        if prior_mark is not None and (at<=prior_mark[0] or market<=prior_mark[1]):
            raise ValueError("duplicate or backwards venue mark clock")
        mark_clocks[key]=(at,market)
        last=at
    points=p["assessments"]
    if type(points) is not list or not 2<=len(points)<=16:
        raise ValueError("bounded assessment points required")
    prior=None
    for r in points:
        exact_fields(r,{"wire_sequence","as_of"})
        integer(r["wire_sequence"],"wire sequence",1,512)
        at=clock(r["as_of"])[0]
        if prior is not None and (r["wire_sequence"]<=prior[0] or at<prior[1]):
            raise ValueError("assessment points must advance")
        prior=(r["wire_sequence"],at)
    return p


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("cross-venue plan pin mismatch")
    p=parse_plan(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(p)+b"\n":
        raise ValueError("plan must be canonical")
    return p
