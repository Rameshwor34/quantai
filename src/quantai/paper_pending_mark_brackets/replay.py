"""Independent local predecessor sources and exact bounded bracket receipt."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_post_outflow_valuation.replay import load_inputs as load_valuation
from quantai.quote_stream.model import canonical, strict_json

from .model import load_fixture
from .review import study

MAX_BYTES=128*1024


def load_inputs(path,pin,valuation_path,valuation_pin,funding_path,funding_pin,settlement_path,settlement_pin,
                fee_path,fee_pin,action_path,action_pin):
    return (load_fixture(path,pin),pin,load_valuation(valuation_path,valuation_pin,funding_path,funding_pin,
            settlement_path,settlement_pin,fee_path,fee_pin,action_path,action_pin))


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact bracket recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
