"""Source-receipt-first local verification and bounded output."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .compare import compare
from .model import load_export

MAX_RECEIPT=128*1024


def load_inputs(export_path,export_pin,signals_path,signals_pin,quotes_path,quotes_pin,paper_pin):
    signals,quotes=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    data=load_export(export_path,export_pin)
    return data,signals,quotes,signals_pin,quotes_pin,paper_pin


def receipt_bytes(*inputs):
    raw=canonical(compare(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("export audit receipt byte bound exceeded")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256 or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact source replay differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
