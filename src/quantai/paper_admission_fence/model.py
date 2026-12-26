"""Strict local generated identity-registry review fixture."""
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
MAX_EVENTS=256
COMMON={"ordinal","observed_at","kind"}
KINDS={"takeover":{"epoch","previous_checkpoint_sha256"},
       "reserve":{"epoch","client_id","logical_id","payload_sha256"},
       "timeout":{"epoch","client_id"},
       "source":{"client_id","payload_sha256","source_version","source_at","reported_state"},
       "coverage":{"epoch","source_at","complete_registry_scope","identities"},
       "review":{"epoch","client_id","logical_id","payload_sha256"}}
STATES={"ack_open","terminal_rejected","terminal_canceled","terminal_filled","unknown"}


def parse_fixture(data):
    exact_fields(data,{"schema","mode","scope_id","max_evidence_age_seconds","checkpoint_ordinal","events",
                       "historical_chain_plan_file_sha256","historical_chain_receipt_sha256"})
    choice(data["schema"],{"quantai.generated-admission-fence.fixture.v1"},"schema")
    choice(data["mode"],{"generated-registry-review-only"},"mode")
    identifier(data["scope_id"])
    if not data["scope_id"].startswith("generated-"):
        raise ValueError("generated namespace required")
    bounded_int(data["max_evidence_age_seconds"],"evidence age",1,3600)
    pin(data["historical_chain_plan_file_sha256"])
    pin(data["historical_chain_receipt_sha256"])
    events=data["events"]
    if type(events) is not list or not 1<=len(events)<=MAX_EVENTS:
        raise ValueError("bounded explicit event tape required")
    bounded_int(data["checkpoint_ordinal"],"checkpoint",1,len(events)-1)
    prev=None
    for i,e in enumerate(events,1):
        if type(e) is not dict or type(e.get("kind")) is not str or e["kind"] not in KINDS:
            raise ValueError("unknown registry event")
        exact_fields(e,COMMON|KINDS[e["kind"]])
        if type(e["ordinal"]) is not int or e["ordinal"]!=i:
            raise ValueError("contiguous local event ordinal required")
        at=clock(e["observed_at"])[0]
        if prev is not None and at<prev:
            raise ValueError("local observation clock reversed")
        prev=at
        if "epoch" in e:
            bounded_int(e["epoch"],"writer epoch",1,MAX_EVENTS)
        if "source_at" in e and clock(e["source_at"])[0]>at:
            raise ValueError("future source evidence")
        for k in ("client_id","logical_id"):
            if k in e:
                identifier(e[k])
        if "payload_sha256" in e:
            pin(e["payload_sha256"])
        if e["kind"]=="takeover":
            if e["previous_checkpoint_sha256"] is not None:
                pin(e["previous_checkpoint_sha256"])
        elif e["kind"]=="source":
            bounded_int(e["source_version"],"source version",1,MAX_EVENTS)
            choice(e["reported_state"],STATES,"reported source state")
        elif e["kind"]=="coverage":
            ids=e["identities"]
            if type(e["complete_registry_scope"]) is not bool or type(ids) is not list or len(ids)>MAX_EVENTS:
                raise ValueError("explicit bounded source coverage required")
            for k in ids:
                identifier(k)
            if ids!=sorted(set(ids)):
                raise ValueError("sorted unique explicit coverage identities required")
    return data


def load_fixture(path,expected):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("registry source file differs")
    data=parse_fixture(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(data)+b"\n":
        raise ValueError("canonical generated registry fixture required")
    return data
