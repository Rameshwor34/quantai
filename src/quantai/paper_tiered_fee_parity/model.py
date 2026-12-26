"""Strict generated unit-based inputs projected exactly to existing native paper lots."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper.model import Cancel, Fixture, Instrument, Policy, Quote, Submit, clock, integer
from quantai.quote_stream.model import canonical, choice, exact_fields, identifier, strict_json

MAX_FILE=256*1024
EVENTS={"quote":{"kind","at","event_at","symbol","source","bid_unit_cents","ask_unit_cents","bid_units","ask_units"},
        "submit":{"kind","at","order_id","symbol","side","units","limit_unit_cents"},
        "cancel":{"kind","at","command_id","order_id"}}


def quantity(v,lot,positive=True):
    n=integer(v,"source units",1 if positive else 0,100000)
    if n%lot:
        raise ValueError("fractional lot conversion forbidden")
    return n//lot


def price(v,tick,lot):
    n=integer(v,"source price cents/unit",1,1000000)
    if n%tick:
        raise ValueError("off source unit tick")
    return integer(n*lot,"projected cents per lot",1,1000000)


def project(data):
    exact_fields(data,{"schema","mode","initial_cash_cents","max_quote_age_seconds","instruments","events","fee_scenarios"})
    choice(data["schema"],{"quantai.generated-tiered-fee-parity.fixture.v1"},"schema")
    choice(data["mode"],{"generated-usd-unit-lot-fixed-fill-review"},"mode")
    cash=integer(data["initial_cash_cents"],"fictional cash",1)
    age=integer(data["max_quote_age_seconds"],"quote age",1,300)
    instruments=data["instruments"]
    if type(instruments) is not list or not 2<=len(instruments)<=4:
        raise ValueError("two to four explicit generated contract specifications required")
    by={}
    for i in instruments:
        exact_fields(i,{"symbol","source","lot_units","unit_tick_cents"})
        identifier(i["symbol"])
        identifier(i["source"])
        if not i["source"].startswith("generated-") or i["symbol"] in by or i["source"] in {v["source"] for v in by.values()}:
            raise ValueError("unique generated source and instrument required")
        integer(i["lot_units"],"lot units",1,100)
        integer(i["unit_tick_cents"],"unit tick",1,100)
        by[i["symbol"]]=i
    scenarios=data["fee_scenarios"]
    if type(scenarios) is not list or not 2<=len(scenarios)<=8:
        raise ValueError("bounded fee scenarios required")
    names=set()
    for s in scenarios:
        exact_fields(s,{"id","fee_by_symbol_side"})
        identifier(s["id"])
        if s["id"] in names:
            raise ValueError("duplicate fee scenario")
        names.add(s["id"])
        exact_fields(s["fee_by_symbol_side"],set(by))
        for spec in s["fee_by_symbol_side"].values():
            exact_fields(spec,{"buy","sell"})
            for fee in spec.values():
                exact_fields(fee,{"min_order_cents","rate_bps"})
                integer(fee["min_order_cents"],"minimum fee",0,1000000)
                integer(fee["rate_bps"],"rate bps",0,10000)
    events=data["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded source tape required")
    native=[]
    prev=None
    ids=set()
    for r in events:
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in EVENTS:
            raise ValueError("unknown event")
        kind=r["kind"]
        exact_fields(r,EVENTS[kind])
        at=clock(r["at"])
        if prev is not None and at<=prev:
            raise ValueError("strict source observation chronology required")
        prev=at
        if kind in {"quote","submit"}:
            if r["symbol"] not in by:
                raise ValueError("undeclared instrument")
            spec=by[r["symbol"]]
            lot,tick=spec["lot_units"],spec["unit_tick_cents"]
        if kind=="quote":
            if r["source"]!=spec["source"]:
                raise ValueError("wrong generated quote source")
            native.append(Quote(r["symbol"],clock(r["event_at"]),at,price(r["bid_unit_cents"],tick,lot),
                                price(r["ask_unit_cents"],tick,lot),quantity(r["bid_units"],lot,False),
                                quantity(r["ask_units"],lot,False)))
        elif kind=="submit":
            if r["order_id"] in ids:
                raise ValueError("duplicate generated command")
            ids.add(r["order_id"])
            native.append(Submit(r["order_id"],at,r["symbol"],r["side"],quantity(r["units"],lot),
                                 price(r["limit_unit_cents"],tick,lot),"GTC"))
        else:
            if r["command_id"] in ids:
                raise ValueError("duplicate generated command")
            ids.add(r["command_id"])
            native.append(Cancel(r["command_id"],at,r["order_id"]))
    return Fixture(tuple(Instrument(k,i["lot_units"],i["unit_tick_cents"]*i["lot_units"],"USD") for k,i in by.items()),
                   Policy(cash,0,cash,cash,len(by),20,100,age),tuple(native)),by


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_FILE)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("generated source file pin differs")
    d=strict_json(raw,maximum=MAX_FILE)
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    project(d)
    return d
