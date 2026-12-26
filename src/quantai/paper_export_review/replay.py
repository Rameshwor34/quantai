"""Independently pinned local review aggregate and exact verification."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.paper_export_audit.model import load_export
from quantai.quote_stream.model import canonical, strict_json

from .model import load_plan
from .review import study

MAX_RECEIPT=256*1024


def load_inputs(plan_path,plan_pin,export_path,export_pin,signals_path,signals_pin,quotes_path,quotes_pin,paper_pin):
    plan=load_plan(plan_path,plan_pin)
    if (plan["export_file_sha256"],plan["signal_file_sha256"],plan["quote_file_sha256"],
            plan["expected_paper_receipt_sha256"])!=(export_pin,signals_pin,quotes_pin,paper_pin):
        raise ValueError("review plan source pins differ")
    data=load_export(export_path,export_pin)
    s,q=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    return plan,data,s,q,signals_pin,quotes_pin,paper_pin,export_pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("review receipt byte bound exceeded")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256 or raw!=receipt_bytes(*inputs):
        raise ValueError("review receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
