"""Pinned scenario anchor plan, explicit journal advance, and redacted receipt."""
from __future__ import annotations

import hashlib

from quantai.forward_paper.model import pin
from quantai.paper.journal import read_bounded
from quantai.paper_admission_fence.model import load_fixture
from quantai.quote_stream.model import bounded_int, canonical, choice, exact_fields, sha, strict_json

from .journal import append, expected_segments, tip, verify

MAX_BYTES=64*1024


def load_inputs(plan_path,plan_pin,fixture_path):
    raw=read_bounded(plan_path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=plan_pin:
        raise ValueError("journal anchor plan differs from independent pin")
    p=strict_json(raw,maximum=MAX_BYTES)
    exact_fields(p,{"schema","mode","fixture_file_sha256","anchors"})
    choice(p["schema"],{"quantai.generated-admission-journal-plan.v1"},"schema")
    choice(p["mode"],{"generated-local-anchor-review-only"},"mode")
    pin(p["fixture_file_sha256"])
    if raw!=canonical(p)+b"\n":
        raise ValueError("canonical anchor plan required")
    data=load_fixture(fixture_path,p["fixture_file_sha256"])
    seg=expected_segments(data,p["fixture_file_sha256"])
    anchors=p["anchors"]
    if type(anchors) is not list or not 2<=len(anchors)<=len(seg):
        raise ValueError("bounded independent journal anchors required")
    prior=-1
    for row in anchors:
        exact_fields(row,{"ordinal","tip_sha256"})
        n=bounded_int(row["ordinal"],"anchor ordinal",0,len(seg)-1)
        pin(row["tip_sha256"])
        if n<=prior or row["tip_sha256"]!=tip(seg[n]):
            raise ValueError("independently pinned anchor differs from fixture replay")
        prior=n
    if anchors[0]["ordinal"]!=0 or anchors[-1]["ordinal"]!=len(seg)-1:
        raise ValueError("genesis and full anchor required")
    return p,plan_pin,data,p["fixture_file_sha256"]


def anchor(plan,ordinal):
    for a in plan["anchors"]:
        if a["ordinal"]==ordinal:
            return a["tip_sha256"]
    raise ValueError("explicit anchor not present in independent plan")


def advance(path,inputs,start,target):
    p,_,data,fp=inputs
    start_tip=anchor(p,start)
    target_tip=anchor(p,target)
    if target<=start:
        raise ValueError("advance requires a later retained target anchor")
    state=verify(path,data,fp,start,start_tip)
    if state["pending_status"] is not None:
        raise ValueError("explicit recovery or fork needed before advance")
    seg=expected_segments(data,fp)
    for i in range(start+1,target+1):
        state=append(path,data,fp,i-1,state["tip_sha256"],tip(seg[i]))
    if state["tip_sha256"]!=target_tip:
        raise ArithmeticError("advance target anchor differs")
    return state


def receipt_bytes(path,inputs,ordinal):
    p,plan_pin,data,fp=inputs
    state=verify(path,data,fp,ordinal,anchor(p,ordinal))
    body={"schema":"quantai.generated-admission-journal.receipt.v1","scope":"local immutable generated identity registry",
          "anchor_plan_file_sha256":plan_pin,"fixture_file_sha256":fp,"journal_state":state,
          "prepared_bytes_are_not_committed":True,"power_loss_or_distributed_lock_guaranteed":False,
          "actual_order_authorized":False,"actual_account_access":False}
    return canonical({**body,"receipt_sha256":sha(body)})+b"\n"


def verify_receipt(path,expected,journal,inputs,ordinal):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(journal,inputs,ordinal):
        raise ValueError("journal receipt pin or exact live verification differs")
    return strict_json(raw,maximum=MAX_BYTES)
