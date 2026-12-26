"""Independent local source pins, bounded receipt, exact recomputation."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.paper_export_audit.model import load_export
from quantai.paper_provider_readonly.model import load_fixture as load_status
from quantai.quote_stream.model import canonical, strict_json

from .compare import study
from .model import load_fixture

MAX_RECEIPT=128*1024


def load_inputs(data_path,data_pin,status_path,status_pin,neutral_path,neutral_pin,signals_path,signal_pin,
                quotes_path,quote_pin,paper_pin,neutral_receipt_pin,status_receipt_pin):
    data=load_fixture(data_path,data_pin)
    status=load_status(status_path,status_pin)
    neutral=load_export(neutral_path,neutral_pin)
    s,q=load_pair(signals_path,signal_pin,quotes_path,quote_pin)
    return data,status,neutral,s,q,data_pin,status_pin,neutral_pin,signal_pin,quote_pin,paper_pin,neutral_receipt_pin,status_receipt_pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("activity receipt exceeds bound")
    return raw


def verify_receipt(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
