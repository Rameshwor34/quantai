"""Independent pinned local cross-witness receipt loading and verification."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.paper_export_audit.model import load_export
from quantai.paper_risk_audit.model import load_plan as load_risk
from quantai.paper_transport_sandbox.model import load_plan as load_transport
from quantai.quote_stream.model import canonical, strict_json

from .model import load_plan
from .review import study

MAX_RECEIPT=256*1024


def load_inputs(plan_path,plan_pin,transport_path,transport_pin,risk_path,risk_pin,export_path,export_pin,
                signals_path,signals_pin,quotes_path,quotes_pin,paper_pin):
    plan=load_plan(plan_path,plan_pin)
    tp=load_transport(transport_path,transport_pin)
    rp=load_risk(risk_path,risk_pin)
    data=load_export(export_path,export_pin)
    s,q=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    return plan,tp,rp,data,s,q,signals_pin,quotes_pin,export_pin,paper_pin,transport_pin,risk_pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("incident receipt exceeds byte bound")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256 or raw!=receipt_bytes(*inputs):
        raise ValueError("incident receipt pin or exact recomputation differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
