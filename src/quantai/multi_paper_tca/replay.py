"""Bounded aggregate-only TCA receipt verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .study import run_tca

MAX_RECEIPT=512*1024


def receipt_bytes(*inputs):
    raw=canonical(run_tca(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("TCA receipt exceeds byte bound")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("TCA receipt differs from independent SHA-256 pin")
    if raw!=receipt_bytes(*inputs):
        raise ValueError("TCA receipt differs from exact recomputation")
    return strict_json(raw,maximum=MAX_RECEIPT)
