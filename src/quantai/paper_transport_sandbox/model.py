"""Strict generated-only in-memory protocol frame and pinned plan."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import MAX_LOTS, MAX_PRICE_CENTS, integer
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_PLAN=512*1024
MAX_FRAMES=512
MAX_SOURCE=256
COMMON={"wire_sequence","delivery_at","kind"}
KINDS={"command":{"command"},"timeout":{"command_id"},"deliver":{"reference"},"recover":{"references"}}
PLAN_FIELDS={"schema","mode","export_file_sha256","signal_file_sha256","quote_file_sha256",
             "expected_paper_receipt_sha256","checkpoint_wire_sequence","frames"}


def parse_reference(value):
    exact_fields(value,{"source_sequence","source_sha256"})
    integer(value["source_sequence"],"source sequence",1,MAX_SOURCE)
    pin(value["source_sha256"])


def parse_command(value):
    if type(value) is not dict or value.get("action") not in ("submit","cancel"):
        raise ValueError("unknown in-memory command")
    common={"action","command_id","order_id"}
    exact_fields(value,common|({"symbol","side","lots","limit_cents","tif"} if value["action"]=="submit" else set()))
    for k in ("command_id","order_id"):
        token(value[k],k,identifier=True)
    if value["action"]=="submit":
        token(value["symbol"],"symbol",identifier=True)
        choice(value["side"],{"buy","sell"},"side")
        integer(value["lots"],"lots",1,MAX_LOTS)
        integer(value["limit_cents"],"limit cents",1,MAX_PRICE_CENTS)
        choice(value["tif"],{"DAY","GTC"},"tif")


def parse_frame(frame):
    if type(frame) is not dict or type(frame.get("kind")) is not str or frame["kind"] not in KINDS:
        raise ValueError("unknown wire frame type")
    kind=frame["kind"]
    exact_fields(frame,COMMON|KINDS[kind])
    integer(frame["wire_sequence"],"wire sequence",1,MAX_FRAMES)
    clock(frame["delivery_at"])
    if kind=="command":
        parse_command(frame["command"])
    elif kind=="timeout":
        token(frame["command_id"],"command identifier",identifier=True)
    elif kind=="deliver":
        parse_reference(frame["reference"])
    else:
        refs=frame["references"]
        if type(refs) is not list or not 1<=len(refs)<=32:
            raise ValueError("bounded recovery reference set required")
        for ref in refs:
            parse_reference(ref)


def parse_plan(plan):
    exact_fields(plan,PLAN_FIELDS)
    choice(plan["schema"],{"quantai.paper-transport-sandbox.plan.v1"},"schema")
    choice(plan["mode"],{"generated-in-memory-only"},"mode")
    for k in ("export_file_sha256","signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256"):
        pin(plan[k])
    frames=plan["frames"]
    if type(frames) is not list or not 3<=len(frames)<=MAX_FRAMES:
        raise ValueError("bounded in-memory frame tape required")
    integer(plan["checkpoint_wire_sequence"],"checkpoint wire sequence",1,len(frames)-1)
    previous=None
    for i,f in enumerate(frames,1):
        parse_frame(f)
        at=clock(f["delivery_at"])[0]
        if f["wire_sequence"]!=i or (previous is not None and at<previous):
            raise ValueError("wire sequence or delivery clock nonmonotone")
        previous=at
    return plan


def load_plan(path:Path,digest):
    raw=read_bounded(path,MAX_PLAN)
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("in-memory plan differs from independent pin")
    plan=parse_plan(strict_json(raw,maximum=MAX_PLAN))
    if raw!=canonical(plan)+b"\n":
        raise ValueError("plan must be exact canonical format")
    return plan
