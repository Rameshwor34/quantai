"""Bounded synthetic legacy account activity profile; no actual export/API client."""
from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path
from uuid import UUID

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper_provider_readonly.model import number, quantity
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_BYTES=512*1024
MAX_ROWS=512
ID_PREFIX=re.compile(r"[A-Za-z0-9_-]{1,40}\Z")
PIN_FIELDS={"provider_status_file_sha256","provider_status_receipt_sha256","neutral_export_file_sha256",
            "neutral_receipt_sha256","signal_file_sha256","quote_file_sha256","paper_receipt_sha256"}
FIELDS={"schema","mode","profile","environment","clock_semantics","as_of","fill_coverage","fee_coverage",
        "account_coverage","activities",*PIN_FIELDS}
FILL_FIELDS={"activity_type","id","order_id","symbol","side","qty","cum_qty","leaves_qty","price",
             "transaction_time","type"}
NONTRADE_FIELDS={"activity_type","id","date","net_amount"}
CORRECTIONS={"CORR","CORRECTION","BUST","TRADE_BUST","TRADE_CORRECTION"}


def uuid(value):
    if type(value) is not str:
        raise ValueError("canonical generated UUID required")
    try:
        if str(UUID(value))!=value:
            raise ValueError("canonical generated UUID required")
    except (ValueError,AttributeError) as exc:
        raise ValueError("canonical generated UUID required") from exc


def activity_id(value):
    if type(value) is not str or value.count("::")!=1:
        raise ValueError("bounded generated opaque activity identity required")
    prefix,suffix=value.split("::")
    if not ID_PREFIX.fullmatch(prefix):
        raise ValueError("bounded activity identity prefix required")
    uuid(suffix)


def signed_minor(value):
    if type(value) is not str or not value:
        raise ValueError("exact signed decimal amount required")
    sign=-1 if value.startswith("-") else 1
    magnitude=number(value[1:] if sign<0 else value)
    result=sign*magnitude*100
    if result.denominator!=1:
        raise ValueError("cash activity must use exact USD cents; no rounding")
    return int(result)


def parse_activity(row):
    if type(row) is not dict or type(row.get("activity_type")) is not str:
        raise ValueError("explicit activity record required")
    token(row["activity_type"],"activity type")
    activity_id(row.get("id"))
    if row["activity_type"]=="FILL":
        exact_fields(row,FILL_FIELDS)
        uuid(row["order_id"])
        token(row["symbol"],"symbol",identifier=True)
        choice(row["side"],{"buy","sell"},"side")
        choice(row["type"],{"fill","partial_fill"},"execution type")
        qty=quantity(row["qty"],positive=True)
        cum=quantity(row["cum_qty"],positive=True)
        leaves=quantity(row["leaves_qty"])
        price=number(row["price"])*100
        if cum<qty or (row["type"]=="fill")!=(leaves==0) or price.denominator!=1 or not 0<price<=10**6:
            raise ValueError("explicit whole-share delta/cumulative/leaves/type/cent price inconsistent")
        clock(row["transaction_time"])
    else:
        # Unknown or unsupported nontrade activities are represented only
        # by this strict generated subset, never interpreted as trade/fee.
        exact_fields(row,NONTRADE_FIELDS)
        if type(row["date"]) is not str:
            raise ValueError("canonical activity date required")
        try:
            if date.fromisoformat(row["date"]).isoformat()!=row["date"]:
                raise ValueError("canonical activity date required")
        except ValueError as exc:
            raise ValueError("canonical activity date required") from exc
        signed_minor(row["net_amount"])
    return row


def parse_fixture(data):
    exact_fields(data,FIELDS)
    choice(data["schema"],{"quantai.generated-account-activity.fixture.v1"},"schema")
    choice(data["mode"],{"offline-generated-readonly"},"mode")
    choice(data["profile"],{"alpaca-legacy-v2-account-activity-subset"},"profile")
    choice(data["environment"],{"paper"},"environment")
    choice(data["clock_semantics"],{"generated-execution-observation-aligned"},"clock semantics")
    for k in PIN_FIELDS:
        pin(data[k])
    for k in ("fill_coverage","fee_coverage","account_coverage"):
        choice(data[k],{"complete_generated_scope","partial_generated_scope"},"coverage")
    end=clock(data["as_of"])[0]
    rows=data["activities"]
    if type(rows) is not list or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError("bounded generated activity rows required")
    previous=None
    for i,item in enumerate(rows,1):
        exact_fields(item,{"delivery_ordinal","observed_at","record"})
        if type(item["delivery_ordinal"]) is not int or item["delivery_ordinal"]!=i:
            raise ValueError("local delivery ordinal is explicit")
        observed,stamp=clock(item["observed_at"])
        if (previous is not None and observed<previous) or observed>end:
            raise ValueError("local observation order or horizon invalid")
        previous=observed
        row=parse_activity(item["record"])
        if row["activity_type"]=="FILL":
            if clock(row["transaction_time"])[0]>observed:
                raise ValueError("future generated transaction observation")
        elif row["date"]>stamp[:10]:
            raise ValueError("nontrade activity date after observation day")
    return data


def load_fixture(path:Path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("activity file differs from independent pin")
    d=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(d)+b"\n":
        raise ValueError("fixture must be exact canonical")
    return d
