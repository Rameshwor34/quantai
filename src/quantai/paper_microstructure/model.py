"""Bounded explicit synthetic top-of-book, command and latency fixture."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.quote_stream.model import canonical, choice, exact_fields, strict_json

MAX_ROWS=512
MAX_MS=10**9
MAX_LOTS=1000
MAX_PRICE=10**6
MAX_FILE=512*1024
FIELDS={"schema","mode","initial_cash_cents","max_quote_age_ms","instruments","events","cutoff_ms"}
COMMON={"kind","at_ms"}
EVENTS={"quote":{"symbol","source","market_ms","bid_cents","ask_cents","bid_capacity_lots","ask_capacity_lots"},
        "submit":{"order_id","symbol","side","lots","limit_cents","ack_latency_ms","queue_ahead_lots"},
        "cancel":{"order_id","cancel_latency_ms"}}


def parse_fixture(data):
    exact_fields(data,FIELDS)
    choice(data["schema"],{"quantai.paper-microstructure.fixture.v1"},"schema")
    choice(data["mode"],{"generated-top-of-book-proxy-only"},"mode")
    integer(data["initial_cash_cents"],"cash",1,10**12)
    integer(data["max_quote_age_ms"],"quote age",1,10000)
    integer(data["cutoff_ms"],"cutoff",1,MAX_MS)
    instruments=data["instruments"]
    if type(instruments) is not list or not 2<=len(instruments)<=4:
        raise ValueError("two to four declared instruments required")
    symbols={}
    for i in instruments:
        exact_fields(i,{"symbol","source","tick_cents"})
        token(i["symbol"],"symbol",identifier=True)
        token(i["source"],"generated source",identifier=True)
        if not i["source"].startswith("generated-") or i["symbol"] in symbols:
            raise ValueError("unique generated instrument source required")
        integer(i["tick_cents"],"tick cents",1,1000)
        symbols[i["symbol"]]=i
    events=data["events"]
    if type(events) is not list or not 1<=len(events)<=MAX_ROWS:
        raise ValueError("bounded event tape required")
    previous=None
    seen=set()
    for e in events:
        if type(e) is not dict or type(e.get("kind")) is not str or e["kind"] not in EVENTS:
            raise ValueError("unknown fixture event")
        kind=e["kind"]
        exact_fields(e,COMMON|EVENTS[kind])
        at=integer(e["at_ms"],"observation ms",0,MAX_MS)
        if previous is not None and at<=previous:
            raise ValueError("external observation clocks must strictly increase")
        previous=at
        if kind in {"quote","submit"}:
            if e["symbol"] not in symbols:
                raise ValueError("undeclared symbol")
            tick=symbols[e["symbol"]]["tick_cents"]
        if kind=="quote":
            token(e["source"],"source",identifier=True)
            if not e["source"].startswith("generated-"):
                raise ValueError("only generated quote identities supported")
            integer(e["market_ms"],"market event ms",0,MAX_MS)
            for k in ("bid_cents","ask_cents"):
                if integer(e[k],k,1,MAX_PRICE)%tick:
                    raise ValueError("quote price not on declared tick")
            for k in ("bid_capacity_lots","ask_capacity_lots"):
                integer(e[k],k,0,MAX_LOTS)
        else:
            token(e["order_id"],"order id",identifier=True)
            if kind=="submit":
                if e["order_id"] in seen:
                    raise ValueError("duplicate submitted order ID")
                seen.add(e["order_id"])
                choice(e["side"],{"buy","sell"},"side")
                integer(e["lots"],"lots",1,MAX_LOTS)
                if integer(e["limit_cents"],"limit cents",1,MAX_PRICE)%tick:
                    raise ValueError("limit not on declared tick")
                integer(e["ack_latency_ms"],"ack latency",1,10000)
                integer(e["queue_ahead_lots"],"queue proxy lots",0,MAX_LOTS)
            else:
                integer(e["cancel_latency_ms"],"cancel latency",1,10000)
            delay=e["ack_latency_ms"] if kind=="submit" else e["cancel_latency_ms"]
            if at+delay>MAX_MS:
                raise ValueError("internal deadline outside clock bound")
    if not any(e["at_ms"]==data["cutoff_ms"] for e in events) or data["cutoff_ms"]>=events[-1]["at_ms"]:
        raise ValueError("cutoff must be an earlier actual observation")
    return data


def load_fixture(path:Path,expected):
    raw=read_bounded(path,MAX_FILE)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("fixture differs from independent file pin")
    data=parse_fixture(strict_json(raw,maximum=MAX_FILE))
    if raw!=canonical(data)+b"\n":
        raise ValueError("fixture must be exact canonical")
    return data
