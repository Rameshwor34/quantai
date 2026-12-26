"""Independent generated source pin and bounded exact receipt verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .model import load_fixture
from .review import study

MAX_RECEIPT=128*1024


def load_inputs(path,pin):
    return load_fixture(path,pin),pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("receipt bound exceeded")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact replay differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
