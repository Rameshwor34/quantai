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
V2_FIELDS={**FIELDS,
           "conversion":{"symbol","announced_at","effective_at","scheduled_settle_at","reason","units_exchanged",
                         "successor_symbol","ratio_numerator","ratio_denominator","cash_cents_per_unit"},
           "unknown_exit":{"symbol","announced_at","effective_at"},
           "conversion_settlement":{"action_id","paid_at","received_whole_successor_units","received_cash_consideration_cents",
                                    "fraction_numerator","fraction_denominator","cash_in_lieu_cents"}}
V2="quantai.generated-action-entitlement.fixture.v2"
V3="quantai.generated-action-entitlement.fixture.v3"
V3_FIELDS={**V2_FIELDS,
           "rights_notice":{"symbol","announced_at","record_at","expires_at","right_type","subscription_symbol",
                            "rights_numerator","rights_denominator","shares_per_right","subscription_cents_per_share"},
           "rights_resolution":{"action_id","resolved_at","outcome","resolved_whole_rights","fraction_numerator",
                                "fraction_denominator","received_shares","cash_credit_cents","cash_debit_cents"}}


def parse_fixture(d):
    base={"schema","mode","source_fee_fixture_sha256","source_fee_receipt_sha256","opening","events","reviews"}
    v3=type(d) is dict and d.get("schema")==V3
    v2=type(d) is dict and d.get("schema") in {V2,V3}
    exact_fields(d,base|({"new_symbols"} if v2 else set()))
    choice(d["schema"],{"quantai.generated-action-entitlement.fixture.v1",V2,V3},"schema")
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
    allowed=set(o["units"])
    if v2:
        new=d["new_symbols"]
        if type(new) is not list or len(new)>8 or len(allowed)+len(new)>16:
            raise ValueError("bounded explicitly zero-opening successor symbols required")
        for symbol in new:
            identifier(symbol)
            if symbol in allowed:
                raise ValueError("duplicate or existing new successor symbol")
            allowed.add(symbol)
    admitted_fields=V3_FIELDS if v3 else V2_FIELDS if v2 else FIELDS
    events=d["events"]
    if type(events) is not list or not 1<=len(events)<=128:
        raise ValueError("bounded generated notice tape required")
    last=start
    for e in events:
        if type(e) is not dict or type(e.get("kind")) is not str or e["kind"] not in admitted_fields:
            raise ValueError("unsupported untyped generated event")
        kind=e["kind"]
        exact_fields(e,COMMON|admitted_fields[kind])
        identifier(e["id"])
        observed=clock(e["observed_at"])[0]
        if observed<last:
            raise ValueError("observation clock reversed")
        last=observed
        if kind in {"split","dividend","unknown_action","conversion","unknown_exit","rights_notice"}:
            if e["symbol"] not in allowed:
                raise ValueError("unknown generated symbol")
            announced=clock(e["announced_at"])[0]
            effective=clock(e["record_at"] if kind in {"dividend","rights_notice"} else e["effective_at"])[0]
            if announced>observed or announced>effective or effective<=start:
                raise ValueError("action announcement/effective/opening chronology invalid")
            if kind=="split":
                for k in ("numerator","denominator"):
                    bounded_int(e[k],k,1,100)
            elif kind=="dividend":
                bounded_int(e["cents_per_unit"],"declared cents per unit",1,100000)
                if clock(e["scheduled_pay_at"])[0]<effective:
                    raise ValueError("scheduled pay before record")
            elif kind=="conversion":
                choice(e["reason"],{"merger","tender","delisting_final_distribution"},"conversion reason")
                bounded_int(e["units_exchanged"],"exchanged whole units",1,100000000)
                n=bounded_int(e["ratio_numerator"],"successor ratio numerator",0,100000)
                den=bounded_int(e["ratio_denominator"],"successor ratio denominator",1,100000)
                bounded_int(e["cash_cents_per_unit"],"declared cash cents per exchanged unit",0,10**8)
                successor=e["successor_symbol"]
                if (n==0 and (successor is not None or den!=1)) or (n>0 and (successor not in allowed or successor==e["symbol"])):
                    raise ValueError("explicit all-cash or distinct declared successor ratio required")
                if clock(e["scheduled_settle_at"])[0]<=effective:
                    raise ValueError("conversion settlement must follow effective time")
            elif kind=="rights_notice":
                choice(e["right_type"],{"subscription_right","warrant"},"fictional right type")
                if e["subscription_symbol"] not in allowed or clock(e["expires_at"])[0]<=effective:
                    raise ValueError("explicit subscription security and expiry after record required")
                for k in ("rights_numerator","rights_denominator","shares_per_right"):
                    bounded_int(e[k],k,1,100000)
                bounded_int(e["subscription_cents_per_share"],"stipulated subscription cents/share",0,10**8)
        else:
            identifier(e["action_id"])
            if not start<clock(e["resolved_at"] if kind=="rights_resolution" else e["paid_at"])[0]<=observed:
                raise ValueError("payment clock not observable")
            if kind=="conversion_settlement":
                bounded_int(e["received_whole_successor_units"],"received whole successor units",0,100000000)
                bounded_int(e["received_cash_consideration_cents"],"received cash consideration",0,10**12)
                n=bounded_int(e["fraction_numerator"],"fraction numerator",0,100000)
                den=bounded_int(e["fraction_denominator"],"fraction denominator",1,100000)
                cil=bounded_int(e["cash_in_lieu_cents"],"explicit cash in lieu",0,10**12)
                if n>=den or (n==0 and (den!=1 or cil!=0)):
                    raise ValueError("settlement fraction and cash-in-lieu scope invalid")
            elif kind=="rights_resolution":
                choice(e["outcome"],{"exercise","sale","lapse","fraction_cash"},"resolution outcome")
                bounded_int(e["resolved_whole_rights"],"resolved whole rights",0,100000000)
                n=bounded_int(e["fraction_numerator"],"resolved fraction numerator",0,100000)
                den=bounded_int(e["fraction_denominator"],"resolved fraction denominator",1,100000)
                if n>=den or (not n and den!=1):
                    raise ValueError("resolved fractional right invalid")
                bounded_int(e["received_shares"],"explicit received shares",0,100000000)
                for k in ("cash_credit_cents","cash_debit_cents"):
                    bounded_int(e[k],k,0,10**12)
            else:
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
