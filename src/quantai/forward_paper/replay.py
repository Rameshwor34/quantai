"""Bounded independently pinned fixture and aggregate-only replay receipt."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, strict_json
from quantai.quote_stream.replay import load_fixture as load_quotes

from .model import MAX_SIGNAL_BYTES, fixture_bytes, parse_fixture
from .schedule import schedule

MAX_RECEIPT=128*1024


def load_signals(path:Path,expected_sha256:str):
    raw=read_bounded(path,MAX_SIGNAL_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("signal fixture file differs from independent SHA-256 pin")
    fixture=parse_fixture(strict_json(raw,maximum=MAX_SIGNAL_BYTES))
    if raw not in (fixture_bytes(fixture),fixture_bytes(fixture)[:-1]):
        raise ValueError("signal fixture must use exact canonical representation")
    return fixture


def load_pair(signal_path:Path,signal_pin:str,quote_path:Path,quote_pin:str):
    signals=load_signals(signal_path,signal_pin)
    if signals.quote_fixture_file_sha256!=quote_pin:
        raise ValueError("independent quote file pin differs from pinned signal fixture")
    return signals,load_quotes(quote_path,quote_pin)


def receipt_bytes(signals,quotes):
    raw=canonical(schedule(signals,quotes).receipt)+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("forward paper receipt exceeds byte bound")
    return raw


def verify_receipt(path:Path,signals,quotes,expected_sha256:str):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("receipt differs from independent SHA-256 pin")
    if raw!=receipt_bytes(signals,quotes):
        raise ValueError("receipt differs from exact source/signal replay")
    return strict_json(raw,maximum=MAX_RECEIPT)
