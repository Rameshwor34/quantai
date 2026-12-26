"""Strict independently pinned incident review declaration."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

MAX_PLAN=64*1024
PIN_FIELDS={"signal_file_sha256","quote_file_sha256","export_file_sha256","transport_plan_file_sha256",
            "risk_plan_file_sha256","expected_paper_receipt_sha256","transport_receipt_sha256",
            "risk_receipt_sha256","checkpoint_state_sha256","checkpoint_trace_sha256","risk_trace_sha256"}
CLASSES={"timeout_ambiguous","stale_or_unavailable_mark","unresolved_reservation","delayed_source_event"}
POINT={"wire_sequence","as_of"}
FIELDS={"schema","mode","cases","interim","final",*PIN_FIELDS}


def point(value):
    exact_fields(value,POINT)
    integer(value["wire_sequence"],"wire sequence",1,512)
    clock(value["as_of"])
    return value["wire_sequence"],clock(value["as_of"])[0]


def parse_plan(plan):
    exact_fields(plan,FIELDS)
    choice(plan["schema"],{"quantai.paper-incident-recovery.plan.v1"},"schema")
    choice(plan["mode"],{"generated-offline-review-only"},"mode")
    for key in PIN_FIELDS:
        pin(plan[key])
    interim_i,interim_t=point(plan["interim"])
    final_i,final_t=point(plan["final"])
    if interim_i>=final_i or interim_t>final_t:
        raise ValueError("review points must advance")
    cases=plan["cases"]
    if type(cases) is not list or len(cases)!=len(CLASSES):
        raise ValueError("exact fixed incident classes required")
    kinds=set()
    ids=set()
    for c in cases:
        exact_fields(c,{"incident_id","class","detected"})
        token(c["incident_id"],"incident label",identifier=True)
        choice(c["class"],CLASSES,"incident class")
        if c["class"] in kinds or c["incident_id"] in ids:
            raise ValueError("duplicate incident class or label")
        kinds.add(c["class"])
        ids.add(c["incident_id"])
        i,t=point(c["detected"])
        if i>interim_i or t>interim_t:
            raise ValueError("detection after review horizon")
    return plan


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_PLAN)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("incident plan differs from independent file pin")
    value=parse_plan(strict_json(raw,maximum=MAX_PLAN))
    if raw!=canonical(value)+b"\n":
        raise ValueError("incident plan requires exact canonical file")
    return value
