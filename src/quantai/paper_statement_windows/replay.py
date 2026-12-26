"""Local independently pinned source and receipt loading."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_activity_readonly.model import load_fixture as load_activity
from quantai.paper_provider_readonly.model import load_fixture as load_status
from quantai.quote_stream.model import canonical, strict_json

from .review import study, validate_plan

MAX_BYTES=128*1024


def load_inputs(plan_path,plan_pin,status_path,status_pin,activity_path,activity_pin):
    raw=read_bounded(plan_path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=plan_pin:
        raise ValueError("plan pin differs")
    p=validate_plan(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(p)+b"\n":
        raise ValueError("canonical plan required")
    return p,load_status(status_path,status_pin),load_activity(activity_path,activity_pin),plan_pin,status_pin,activity_pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
