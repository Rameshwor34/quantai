"""Independent local revision and prior-window pins with exact replay."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_activity_readonly.model import load_fixture
from quantai.paper_statement_windows.replay import load_inputs as prior_load
from quantai.quote_stream.model import canonical, strict_json

from .review import study, validate_plan

MAX_BYTES=128*1024


def load_inputs(plan,plan_pin,revision,revision_pin,prior_plan,prior_plan_pin,status,status_pin,prior,prior_pin):
    raw=read_bounded(plan,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=plan_pin:
        raise ValueError("revision plan differs from independent pin")
    p=validate_plan(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(p)+b"\n":
        raise ValueError("canonical revision plan required")
    return p,load_fixture(revision,revision_pin),plan_pin,revision_pin,prior_load(
        prior_plan,prior_plan_pin,status,status_pin,prior,prior_pin)


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("revision receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("revision receipt pin or recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
