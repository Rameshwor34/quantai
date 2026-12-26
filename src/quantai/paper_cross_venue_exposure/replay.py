"""Bounded independently pinned local exposure receipt and exact verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_status_reconciliation.model import load_fixture
from quantai.quote_stream.model import canonical, strict_json

from .model import load_plan
from .review import study

MAX_RECEIPT=256*1024


def load_inputs(plan_path,plan_pin,fixture_path,fixture_pin,expected_status_receipt):
    plan=load_plan(plan_path,plan_pin)
    if (plan["status_fixture_file_sha256"],plan["status_receipt_sha256"])!=(fixture_pin,expected_status_receipt):
        raise ValueError("independent source pins differ from declared exposure plan")
    return plan,load_fixture(fixture_path,fixture_pin),fixture_pin,expected_status_receipt


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("exposure receipt exceeds byte bound")
    return raw


def verify_receipt(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact recomputation differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
