"""Local, independently pinned files and bounded redacted receipt verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_activity_readonly.replay import load_inputs as activity_load
from quantai.paper_statement_revision.replay import load_inputs as revision_load
from quantai.paper_statement_windows.replay import load_inputs as window_load
from quantai.quote_stream.model import canonical, exact_fields, strict_json

from .review import FILE_KEYS, study, validate_plan

MAX_BYTES=128*1024


def load_inputs(plan_path,plan_pin,paths):
    raw=read_bounded(plan_path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=plan_pin:
        raise ValueError("chain plan differs from independent pin")
    p=validate_plan(strict_json(raw,maximum=MAX_BYTES))
    if raw!=canonical(p)+b"\n":
        raise ValueError("canonical chain plan required")
    exact_fields(paths,FILE_KEYS)
    files,receipts=p["files"],p["receipts"]
    def pairs(*names):
        return tuple(v for k in names for v in (paths[k],files[k]))
    a=activity_load(*pairs("activity","status","neutral","signals","quotes"),
                    receipts["native_paper"],receipts["neutral"],receipts["status"])
    w=window_load(*pairs("windows_plan","status","activity"))
    r=revision_load(*pairs("revision_plan","revision_capture","windows_plan","status","activity"))
    return p,plan_pin,a,w,r


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("redacted evidence receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("chain receipt pin or exact recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
