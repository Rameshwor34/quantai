"""Bounded local receipt and exact recomputation."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .audit import run_audit
from .model import load_plan

MAX_RECEIPT=128*1024


def load_inputs(plan_path,plan_pin,signals_path,signals_pin,quotes_path,quotes_pin):
    plan=load_plan(plan_path,plan_pin)
    if (plan.signal_file_sha256,plan.quote_file_sha256)!=(signals_pin,quotes_pin):
        raise ValueError("risk policy file source pins do not match supplied pins")
    s,q=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    return plan,s,q,signals_pin,quotes_pin


def receipt_bytes(*inputs):
    raw=canonical(run_audit(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("risk receipt too large")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256 or raw!=receipt_bytes(*inputs):
        raise ValueError("risk receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
