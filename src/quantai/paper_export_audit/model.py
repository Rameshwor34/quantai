"""Strict bounded synthetic order lifecycle and provenance format."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import MAX_LOTS, MAX_PRICE_CENTS, integer
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_ROWS=10000
MAX_BYTES=2*1024*1024
KINDS={
    "submit":{"symbol","side","lots","limit_cents","tif"},
    "ack":set(),
    "partial":{"lots","price_cents","gross_cents","fee_cents"},
    "executed":{"lots","price_cents","gross_cents","fee_cents"},
    "cancel":{"reason"},
    "reject":{"reason"},
    "expire":{"reason"},
}
COMMON={"event_id","sequence","source_at","order_id","kind"}
FIELDS={"schema","mode","clock_semantics","sequence_semantics","coverage","last_expected_sequence",
        "signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256","initial_cash_cents",
        "symbols","rows"}


def parse_event(row):
    if type(row) is not dict or type(row.get("kind")) is not str or row["kind"] not in KINDS:
        raise ValueError("unknown neutral lifecycle event")
    kind=row["kind"]
    exact_fields(row,COMMON|KINDS[kind])
    token(row["event_id"],"export event id",identifier=True)
    token(row["order_id"],"export order id",identifier=True)
    integer(row["sequence"],"declared contiguous sequence",1,MAX_ROWS)
    clock(row["source_at"])
    if kind=="submit":
        token(row["symbol"],"neutral instrument",identifier=True)
        choice(row["side"],{"buy","sell"},"side")
        integer(row["lots"],"requested lots",1,MAX_LOTS)
        integer(row["limit_cents"],"limit cents",1,MAX_PRICE_CENTS)
        choice(row["tif"],{"GTC","DAY"},"time in force")
    elif kind in ("partial","executed"):
        integer(row["lots"],"explicit fill delta lots",1,MAX_LOTS)
        integer(row["price_cents"],"fill price cents",1,MAX_PRICE_CENTS)
        integer(row["gross_cents"],"gross cents",1,MAX_LOTS*MAX_PRICE_CENTS)
        integer(row["fee_cents"],"fee cents",0,MAX_LOTS*MAX_PRICE_CENTS)
        if row["gross_cents"]!=row["lots"]*row["price_cents"]:
            raise ValueError("fill principal does not match quantity x price")
    elif kind in ("reject","cancel","expire"):
        token(row["reason"],"reason",identifier=True)
    return row


def parse_export(value):
    exact_fields(value,FIELDS)
    choice(value["schema"],{"quantai.neutral-paper-export.v1"},"schema")
    choice(value["mode"],{"synthetic-export-only"},"mode")
    choice(value["clock_semantics"],{"simulated-observation-utc"},"clock semantics")
    choice(value["sequence_semantics"],{"contiguous-complete-local-export"},"sequence semantics")
    choice(value["coverage"],{"complete","prefix"},"coverage")
    integer(value["last_expected_sequence"],"declared sequence horizon",1,MAX_ROWS)
    for k in ("signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256"):
        pin(value[k])
    integer(value["initial_cash_cents"],"initial cash",1)
    symbols=value["symbols"]
    if type(symbols) is not list or not 1<=len(symbols)<=32:
        raise ValueError("bounded instrument list required")
    for s in symbols:
        token(s,"symbol",identifier=True)
    if symbols!=sorted(set(symbols)):
        raise ValueError("sorted unique symbols required")
    rows=value["rows"]
    if type(rows) is not list or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError("bounded nonempty synthetic export required")
    for row in rows:
        parse_event(row)
        if row["sequence"]>value["last_expected_sequence"]:
            raise ValueError("row beyond declared export horizon")
        if row["kind"]=="submit" and row["symbol"] not in symbols:
            raise ValueError("undeclared instrument")
    return value


def load_export(path:Path,expected_sha256):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("export differs from independent file pin")
    data=parse_export(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(data)+b"\n":
        raise ValueError("export requires exact canonical newline format")
    return data
