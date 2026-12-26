"""Strict narrow generated Alpaca-v2-like order status subset; no request schema."""
from __future__ import annotations

import hashlib
import re
from fractions import Fraction
from pathlib import Path
from uuid import UUID

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_BYTES=512*1024
MAX_ROWS=512
MAX_QTY=100000
NUM=re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,8})?\Z")
TIMES={"created_at","updated_at","submitted_at","filled_at","canceled_at","expired_at","failed_at"}
ROW_FIELDS={"id","client_order_id","symbol","asset_class","qty","filled_qty","filled_avg_price","limit_price",
            "side","type","time_in_force","order_class","notional","extended_hours","legs","replaces",
            "replaced_by","status",*TIMES}
FIELDS={"schema","mode","provider_profile","environment","coverage","as_of","neutral_export_file_sha256",
        "signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256","neutral_import_receipt_sha256","snapshots"}


def number(v):
    if type(v) is not str or not NUM.fullmatch(v):
        raise ValueError("bounded nonnegative decimal string required")
    return Fraction(v)


def quantity(v,*,positive=False):
    n=number(v)
    if n.denominator!=1 or n>MAX_QTY or (positive and n<=0):
        raise ValueError("whole-share generated subset only")
    return int(n)


def parse_row(r):
    exact_fields(r,ROW_FIELDS)
    if type(r["id"]) is not str:
        raise ValueError("canonical order UUID required")
    try:
        if str(UUID(r["id"]))!=r["id"]:
            raise ValueError("canonical order UUID required")
    except (ValueError,AttributeError) as exc:
        raise ValueError("canonical order UUID required") from exc
    token(r["client_order_id"],"client order id",identifier=True)
    token(r["symbol"],"symbol",identifier=True)
    token(r["status"],"reported status")
    choice(r["asset_class"],{"us_equity"},"asset class")
    choice(r["side"],{"buy","sell"},"side")
    choice(r["type"],{"limit"},"type")
    choice(r["time_in_force"],{"day","gtc"},"time in force")
    choice(r["order_class"],{"simple"},"order class")
    if (r["notional"] is not None or r["extended_hours"] is not False
            or r["legs"] not in (None,[]) or r["replaces"] is not None or r["replaced_by"] is not None):
        raise ValueError("notional, extended-hours, multi-leg or replacement unsupported")
    qty=quantity(r["qty"],positive=True)
    filled=quantity(r["filled_qty"])
    limit=number(r["limit_price"])*100
    if filled>qty or limit.denominator!=1 or not 0<limit<=10**6:
        raise ValueError("qty/filled_qty or exact cent limit outside supported subset")
    avg=None if r["filled_avg_price"] is None else number(r["filled_avg_price"])
    if (filled>0 and (avg is None or avg<=0)) or (filled==0 and avg not in (None,0)):
        raise ValueError("reported cumulative average inconsistent with quantity")
    if r["status"]=="partially_filled" and not 0<filled<qty:
        raise ValueError("partial status inconsistent with cumulative quantity")
    if r["status"]=="filled" and filled!=qty:
        raise ValueError("filled status inconsistent with cumulative quantity")
    if r["status"] in {"canceled","expired"} and filled>=qty:
        raise ValueError("terminal residual status inconsistent with quantity")
    if r["status"]=="rejected" and filled!=0:
        raise ValueError("rejected status inconsistent with cumulative quantity")
    created=clock(r["created_at"])[0]
    updated=clock(r["updated_at"])[0]
    if created>updated:
        raise ValueError("created timestamp after update")
    for key in TIMES-{"created_at","updated_at"}:
        if r[key] is not None and clock(r[key])[0]>updated:
            raise ValueError("provider-like timestamp after reported update")
    # submitted_at may precede created_at because provider database and
    # submission processing are asynchronous; do not invent ordering.
    return r


def parse_fixture(d):
    exact_fields(d,FIELDS)
    choice(d["schema"],{"quantai.generated-provider-status.fixture.v1"},"schema")
    choice(d["mode"],{"offline-generated-readonly"},"mode")
    choice(d["provider_profile"],{"alpaca-trading-v2-order-status-subset"},"profile")
    choice(d["environment"],{"paper"},"environment")
    choice(d["coverage"],{"complete_generated_order_set","partial_generated_order_set"},"coverage")
    asof=clock(d["as_of"])[0]
    for name in ("neutral_export_file_sha256","signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256",
                 "neutral_import_receipt_sha256"):
        pin(d[name])
    rows=d["snapshots"]
    if type(rows) is not list or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError("bounded generated snapshots required")
    frontier=None
    for i,v in enumerate(rows,1):
        exact_fields(v,{"delivery_ordinal","observed_at","record"})
        if type(v["delivery_ordinal"]) is not int or v["delivery_ordinal"]!=i:
            raise ValueError("local delivery ordinal mismatch")
        observed=clock(v["observed_at"])[0]
        if (frontier is not None and observed<frontier) or observed>asof:
            raise ValueError("snapshot observation sequence/clock invalid")
        frontier=observed
        parse_row(v["record"])
        if clock(v["record"]["updated_at"])[0]>observed:
            raise ValueError("future provider-like status snapshot")
    return d


def load_fixture(path:Path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("generated provider-like file pin differs")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("fixture must be exact canonical")
    return d
