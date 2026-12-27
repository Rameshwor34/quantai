"""Strict fictional gross, deduction, payout and refund evidence."""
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
CURRENCIES={"USD":2,"EUR":2,"JPY":0}
COMMON={"ordinal","id","kind","action","source_at","observed_at"}
FIELDS={"holding":{"record_units"},"notice":{"gross_minor_per_unit"},
        "statement":{"currency","gross_minor","withheld_minor","fee_minor","net_minor"},
        "fx":{"from_currency","to_currency","numerator","denominator","expires_at"},
        "payment":{"currency","credit_minor"},"refund":{"currency","credit_minor"}}
V2="quantai.generated-dividend-distribution.fixture.v2"
V2_FIELDS={**FIELDS,"classification":{"currency","distribution_type"},
           "basis_statement":{"currency","basis_before_minor","basis_reduction_minor","basis_after_minor"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","actions","events","reviews"})
    choice(d["schema"],{"quantai.generated-dividend-distribution.fixture.v1",V2},"schema")
    v2=d["schema"]==V2
    fields=V2_FIELDS if v2 else FIELDS
    choice(d["mode"],{"fictional-stated-deductions-only"},"mode")
    actions=d["actions"]
    if type(actions) is not list or not 1<=len(actions)<=12:
        raise ValueError("bounded fictional actions required")
    by={}
    for a in actions:
        exact_fields(a,{"id","symbol","entitlement_currency","entitlement_minor_units","payout_currency",
                        "payout_minor_units","record_at","scheduled_pay_at"}|({"ex_at"} if v2 else set()))
        if v2:
            # Record and ex date are independent supplied labels. Special
            # distributions may have an ex date after the payable date.
            clock(a["ex_at"])
        identifier(a["id"])
        identifier(a["symbol"])
        if a["id"] in by or not a["id"].startswith("generated-"):
            raise ValueError("unique generated action id required")
        by[a["id"]]=a
        for key in ("entitlement","payout"):
            cur=a[key+"_currency"]
            scale=a[key+"_minor_units"]
            choice(cur,set(CURRENCIES),"currency")
            if type(scale) is not int or scale!=CURRENCIES[cur]:
                raise ValueError("explicit currency minor-unit scale differs")
        if clock(a["scheduled_pay_at"])[0]<=clock(a["record_at"])[0]:
            raise ValueError("payment schedule must follow record boundary")
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded generated statement tape required")
    prev=-1
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in fields:
            raise ValueError("unsupported evidence kind")
        exact_fields(r,COMMON|fields[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observation ordinal required")
        identifier(r["id"])
        identifier(r["action"])
        if r["action"] not in by:
            raise ValueError("unknown generated action")
        a=by[r["action"]]
        src,obs=(clock(r[k])[0] for k in ("source_at","observed_at"))
        record=clock(a["record_at"])[0]
        if src>obs or obs<prev:
            raise ValueError("source/observation chronology invalid")
        prev=obs
        kind=r["kind"]
        if kind=="holding":
            if src!=record:
                raise ValueError("holding source must be exact record clock")
            bounded_int(r["record_units"],"explicit record units",0,100000)
        elif kind=="notice":
            if src>record:
                raise ValueError("notice source after record")
            bounded_int(r["gross_minor_per_unit"],"gross minor/unit",0,10**9)
        elif kind=="fx":
            if (a["payout_currency"]==a["entitlement_currency"] or r["from_currency"]!=a["entitlement_currency"]
                    or r["to_currency"]!=a["payout_currency"] or src<record or clock(r["expires_at"])[0]<=src):
                raise ValueError("explicit directed conversion pair/clock differs")
            bounded_int(r["numerator"],"FX numerator",1,10**9)
            bounded_int(r["denominator"],"FX denominator",1,10**9)
        elif kind=="classification":
            if r["currency"]!=a["entitlement_currency"]:
                raise ValueError("classification currency differs")
            choice(r["distribution_type"],{"regular_cash_income","special_cash_income","return_of_capital","unclassified"},"declared distribution classification")
        else:
            cur=a["payout_currency"] if kind=="payment" else a["entitlement_currency"]
            if r["currency"]!=cur or src<=record:
                raise ValueError("statement/credit scope or time differs")
            for k in fields[kind]-{"currency"}:
                bounded_int(r[k],k,0,10**14)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded review windows required")
    prev,cutprev=-1,0
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(rows))
        if (w["id"] in ids or at<=prev or cut<cutprev or clock(rows[cut-1]["observed_at"])[0]>at
                or (cut<len(rows) and clock(rows[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must contain whole observed prefix")
        ids.add(w["id"])
        prev,cutprev=at,cut
        exact_fields(w["coverage"],set(by))
        for c in w["coverage"].values():
            exact_fields(c,{"entitlement","statement","payout","refund"}|({"classification","basis"} if v2 else set()))
            for state in c.values():
                choice(state,{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated dividend fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    return d
