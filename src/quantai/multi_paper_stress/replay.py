"""Local exact plan and fixture pin verification, aggregate stress receipt."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json

from .model import MAX_PLAN_BYTES, parse_plan, plan_bytes
from .study import run_study

MAX_RECEIPT=512*1024


def load_plan(path:Path,expected_sha256:str):
    raw=read_bounded(path,MAX_PLAN_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("stress plan differs from independent SHA-256 pin")
    plan=parse_plan(strict_json(raw,maximum=MAX_PLAN_BYTES))
    if raw!=plan_bytes(plan):
        raise ValueError("stress plan requires exact canonical newline representation")
    return plan


def load_inputs(plan_path:Path,plan_pin:str,signals_path:Path,signals_pin:str,quotes_path:Path,quotes_pin:str):
    plan=load_plan(plan_path,plan_pin)
    if plan.signal_file_sha256!=signals_pin or plan.quote_file_sha256!=quotes_pin:
        raise ValueError("stress plan differs from independent source pair pins")
    signals,quotes=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    return plan,signals,quotes,signals_pin,quotes_pin


def receipt_bytes(*inputs):
    raw=canonical(run_study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("stress receipt exceeds byte bound")
    return raw


def verify_receipt(path:Path,expected_sha256:str,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("stress receipt differs from independent SHA-256 pin")
    if raw!=receipt_bytes(*inputs):
        raise ValueError("stress receipt differs from exact predeclared replay")
    return strict_json(raw,maximum=MAX_RECEIPT)
