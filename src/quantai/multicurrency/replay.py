"""Bounded deterministic aggregate receipt for offline exact valuation."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

from .model import MAX_INPUT_BYTES, Fixture, canonical, parse_fixture, sha, strict_json
from .scenario import scenario_result
from .valuation import attribution, value_basket

MAX_RECEIPT_BYTES = 256 * 1024
SCOPE = ("Fixture-only fixed-basket valuation; supplied marks and reference rates are not independently "
         "authenticated. No trades, broker, leverage, live market connection, or investment performance claim.")


def checked_path(path: Path, *, existing_file: bool):
    if not isinstance(path,Path):
        raise ValueError("explicit local path required")
    path = path.absolute()
    if str(path).startswith(("\\\\","//")) or ".." in path.parts:
        raise ValueError("only local paths supported")
    check = path if existing_file else path.parent
    for item in (check,*check.parents):
        st = item.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
            raise ValueError("symbolic/reparse paths not supported")
        if item != path and not stat.S_ISDIR(st.st_mode):
            raise ValueError("non-directory parent")
    if existing_file and not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("regular local file required")
    return path


def read_bounded(path: Path, maximum: int):
    path = checked_path(path,existing_file=True)
    before = path.lstat()
    if before.st_size > maximum:
        raise ValueError("local file exceeds bound")
    with path.open("rb") as stream:
        actual = os.fstat(stream.fileno())
        if not os.path.samestat(before,actual):
            raise ValueError("local file identity changed")
        raw = stream.read(maximum+1)
        after = os.fstat(stream.fileno())
    if (len(raw) != before.st_size or len(raw) > maximum or actual.st_size != after.st_size
            or actual.st_mtime_ns != after.st_mtime_ns or not os.path.samestat(after,path.lstat())):
        raise ValueError("local file changed during read")
    return raw


def load_fixture(path: Path, expected_sha256: str):
    raw = read_bounded(path,MAX_INPUT_BYTES)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("fixture file differs from independent SHA-256 pin")
    fixture = parse_fixture(strict_json(raw))
    encoded = canonical(fixture.document())
    if raw not in {encoded,encoded+b"\n"}:
        raise ValueError("fixture representation is not exact canonical JSON")
    return fixture


def replay(fixture: Fixture):
    if type(fixture) is not Fixture:
        raise ValueError("strict fixture only")
    body = {"schema":"quantai.multicurrency.receipt.v1","mode":"offline-valuation","scope":SCOPE,
            "fixture_sha256":sha(fixture.document()),"base_currency":fixture.base_currency,
            "anchor_currency":fixture.anchor_currency,
            "opening":value_basket(fixture,fixture.opening_at).document(),
            "closing":value_basket(fixture,fixture.closing_at).document(),
            "attribution":attribution(fixture),
            "scenarios":[scenario_result(fixture,s) for s in fixture.scenarios]}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(fixture: Fixture):
    raw = canonical(replay(fixture))+b"\n"
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("valuation receipt exceeds byte bound")
    return raw


def verify_receipt(path: Path,fixture: Fixture,expected_sha256: str):
    raw = read_bounded(path,MAX_RECEIPT_BYTES)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("receipt file differs from independent SHA-256 pin")
    if raw != receipt_bytes(fixture):
        raise ValueError("receipt differs from exact fixture replay")
    return strict_json(raw)
