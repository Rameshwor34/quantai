"""Independent generated predecessor source pins and bounded exact receipt."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_action_entitlement.model import load_fixture as load_action
from quantai.paper_cash_funding_review.model import load_fixture as load_funding
from quantai.paper_settlement_boundary.model import load_fixture as load_settlement
from quantai.paper_tiered_fee_parity.model import load_fixture as load_fee
from quantai.quote_stream.model import canonical, strict_json

from .model import load_fixture
from .review import study

MAX_BYTES=128*1024


def load_inputs(path,pin,funding_path,funding_pin,settlement_path,settlement_pin,fee_path,fee_pin,action_path,action_pin):
    return (load_fixture(path,pin),pin,load_funding(funding_path,funding_pin),funding_pin,
            load_settlement(settlement_path,settlement_pin),settlement_pin,load_fee(fee_path,fee_pin),fee_pin,
            load_action(action_path,action_pin),action_pin)


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact correction recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
