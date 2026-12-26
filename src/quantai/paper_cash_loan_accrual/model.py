"""Strict fictional principal, rate and separate debit evidence."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import (
    NS,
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
COMMON={"ordinal","id","kind","loan","source_at","observed_at"}
FIELDS={"principal":{"signed_minor"},"rate":{"period","annual_bps"},"debit":{"period","currency","debit_minor"}}
DAY_NS=86400*NS


def parse_fixture(d):
    exact_fields(d,{"schema","mode","day_count","rounding","loans","events","reviews"})
    choice(d["schema"],{"quantai.generated-cash-loan-accrual.fixture.v1"},"schema")
    choice(d["mode"],{"generated-principal-rate-debit-claims-only"},"mode")
    choice(d["day_count"],{"fictional-simple-act365-utc-seconds"},"day count")
    choice(d["rounding"],{"ceil-per-completed-period-minor"},"rounding")
    loans=d["loans"]
    if type(loans) is not list or not 1<=len(loans)<=8:
        raise ValueError("bounded generated loans required")
    names={}
    for loan in loans:
        exact_fields(loan,{"id","currency","minor_units","opening_principal_minor","periods"})
        identifier(loan["id"])
        if loan["id"] in names or not loan["id"].startswith("generated-"):
            raise ValueError("unique fictional loan id required")
        names[loan["id"]]=loan
        choice(loan["currency"],set(CURRENCIES),"currency")
        if type(loan["minor_units"]) is not int or loan["minor_units"]!=CURRENCIES[loan["currency"]]:
            raise ValueError("currency minor unit scale differs")
        bounded_int(loan["opening_principal_minor"],"opening principal",0,10**12)
        periods=loan["periods"]
        if type(periods) is not list or not 1<=len(periods)<=16:
            raise ValueError("bounded explicit accrual periods required")
        prev=None
        for i,p in enumerate(periods,1):
            exact_fields(p,{"index","starts_at","ends_at","due_at"})
            start,end,due=(clock(p[k])[0] for k in ("starts_at","ends_at","due_at"))
            if (type(p["index"]) is not int or p["index"]!=i or not 0<end-start<=31*DAY_NS
                    or due<=end or (prev is not None and start!=prev)):
                raise ValueError("explicit contiguous periods and due clocks required")
            prev=end
    rows=d["events"]
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("bounded generated evidence required")
    prev=-1
    for i,r in enumerate(rows,1):
        if type(r) is not dict or type(r.get("kind")) is not str or r["kind"] not in FIELDS:
            raise ValueError("unsupported claim")
        exact_fields(r,COMMON|FIELDS[r["kind"]])
        if type(r["ordinal"]) is not int or r["ordinal"]!=i:
            raise ValueError("contiguous observed ordinal required")
        identifier(r["id"])
        identifier(r["loan"])
        if r["loan"] not in names:
            raise ValueError("unknown loan")
        loan=names[r["loan"]]
        periods=loan["periods"]
        src,obs=(clock(r[k])[0] for k in ("source_at","observed_at"))
        if src>obs or obs<prev:
            raise ValueError("invalid observation/source clock")
        prev=obs
        if r["kind"]=="principal":
            if not clock(periods[0]["starts_at"])[0]<=src<clock(periods[-1]["ends_at"])[0]:
                raise ValueError("principal source outside declared periods")
            if not bounded_int(r["signed_minor"],"signed principal change",-10**12,10**12):
                raise ValueError("nonzero principal change required")
        else:
            index=bounded_int(r["period"],"explicit period",1,len(periods))
            p=periods[index-1]
            if r["kind"]=="rate":
                if src!=clock(p["starts_at"])[0]:
                    raise ValueError("rate source clock must name period start")
                bounded_int(r["annual_bps"],"fictional annual rate bps",0,100000)
            else:
                if r["currency"]!=loan["currency"] or src<=clock(p["ends_at"])[0]:
                    raise ValueError("debit currency/clock differs")
                bounded_int(r["debit_minor"],"explicit unsigned debit minor",0,10**12)
    reviews=d["reviews"]
    if type(reviews) is not list or not 1<=len(reviews)<=16:
        raise ValueError("bounded review clocks required")
    prev,cut_prev=-1,0
    ids=set()
    for w in reviews:
        exact_fields(w,{"id","at","through_ordinal","coverage"})
        identifier(w["id"])
        at=clock(w["at"])[0]
        cut=bounded_int(w["through_ordinal"],"review cut",1,len(rows))
        if (w["id"] in ids or cut<cut_prev or at<=prev or clock(rows[cut-1]["observed_at"])[0]>at
                or (cut<len(rows) and clock(rows[cut]["observed_at"])[0]<=at)):
            raise ValueError("review must contain entire observation prefix")
        prev,cut_prev=at,cut
        ids.add(w["id"])
        exact_fields(w["coverage"],set(names))
        for c in w["coverage"].values():
            exact_fields(c,{"principal","rate","debit"})
            for state in c.values():
                choice(state,{"complete_generated_scope","partial_generated_scope"},"coverage")
    return d


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent generated accrual fixture differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("canonical generated accrual fixture required")
    return d
