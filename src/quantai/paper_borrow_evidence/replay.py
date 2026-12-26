"""Independent generated source pins and exact bounded receipt verification."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .model import load_fixture
from .review import study

MAX_BYTES=128*1024


def load_inputs(path,pin):
    return load_fixture(path,pin),pin


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact generated claim recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
