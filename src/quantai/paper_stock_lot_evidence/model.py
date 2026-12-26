"""Bounded fictional acquisition, disposal and explicit allocation claims."""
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
COMMON={"ordinal","id","kind","scope","source_at","observed_at"}
FIELDS={"acquisition":{"units","gross_minor","fee_minor"},"disposal":{"units","gross_minor","fee_minor"},
        "allocation":{"disposal_id","lots"}}


def parse_fixture(d):
    exact_fields(d,{"schema","mode","scopes","events","reviews"})
    choice(d["schema"],{"quantai.generated-stock-lot.fixture.v1"},"schema")
    choice(d["mode"],{"generated-explicit-lot-allocation-only"},"mode")
    scopes=d["scopes"]
    if type(scopes) is not list or not 1<=len(scopes)<=8:
        raise ValueError("bounded fictional scopes required")
    by={}
    for s in scopes:
        exact_fields(s,{"id","symbol","currency","minor_units","starts_at","opening_state"})
        identifier(s["id"])
        identifier(s["symbol"])
        if s["id"] in by or not s["id"].startswith("generated-"):
            raise ValueError("unique generated scope required")
        by[s["id"]]=s
        choice(s["currency"],set(CURRENCIES),"currency")
        if type(s["minor_units"]) is not int or s["minor_units"]!=CURRENCIES[s["currency"]]:
            raise ValueError("currency minor-unit scale differs")
        clock(s["starts_at"])
        choice(s["opening_state"],{"zero_declared_generated_lots"},"opening state")
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded fictional lot observation tape required")
    prev=-1
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported evidence kind")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observed ordinal required")
        identifier(r["id"])
        identifier(r["scope"])
        if r["scope"] not in by:
            raise ValueError("unknown generated scope")
        src,obs=(clock(r[k])[0] for k in ("source_at","observed_at"))
        if src>obs or obs<prev or src<clock(by[r["scope"]]["starts_at"])[0]:
            raise ValueError("source/observation chronology invalid")
        prev=obs
        if r["kind"]=="allocation":
            identifier(r["disposal_id"])
            lots=r["lots"]
            if type(lots) is not list or not 1<=len(lots)<=16:
                raise ValueError("bounded explicit lot allocations required")
            ids=set()
            for lot in lots:
                exact_fields(lot,{"lot_id","units"})
                identifier(lot["lot_id"])
                if lot["lot_id"] in ids:
                    raise ValueError("duplicate lot allocation identity")
                ids.add(lot["lot_id"])
                bounded_int(lot["units"],"allocated whole units",1,1000000)
        else:
            bounded_int(r["units"],"whole units",1,1000000)
            bounded_int(r["gross_minor"],"explicit gross minor",0,10**12)
            bounded_int(r["fee_minor"],"explicit fee minor",0,10**12)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded reviews required")
    prev,cutprev=-1,0
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(rows))
        if (w["id"] in ids or cut<cutprev or at<=prev or clock(rows[cut-1]["observed_at"])[0]>at
                or (cut<len(rows) and clock(rows[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must capture whole observed prefix")
        ids.add(w["id"])
        prev,cutprev=at,cut
        exact_fields(w["coverage"],set(by))
        for cov in w["coverage"].values():
            choice(cov,{"complete_generated_scope","partial_generated_scope"},"scope coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated lot fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated fixture required")
    return d
