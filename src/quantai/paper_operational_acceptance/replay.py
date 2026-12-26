"""Bounded deterministic acceptance pack and independently pinned exact verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_cross_venue_exposure.model import load_plan as load_exposure
from quantai.paper_status_reconciliation.model import load_fixture
from quantai.quote_stream.model import canonical, strict_json

from .evaluate import study
from .model import load_plan

MAX_RECEIPT=256*1024


def load_inputs(plan_path,plan_pin,fixture_path,fixture_pin,exposure_path,exposure_pin,status_receipt_pin,exposure_receipt_pin):
    plan=load_plan(plan_path,plan_pin)
    return (plan,load_fixture(fixture_path,fixture_pin),load_exposure(exposure_path,exposure_pin),
            fixture_pin,exposure_pin,status_receipt_pin,exposure_receipt_pin)


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("acceptance receipt exceeds bound")
    return raw


def verify_receipt(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt independent pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
