"""Deterministic aggregate-only synthetic paper receipt and verification."""
from __future__ import annotations

import hashlib
from pathlib import Path

from .adapter import offline_source
from .journal import read_bounded
from .model import MAX_FIXTURE_BYTES, MAX_SAFE_INTEGER, Fixture, canonical, digest, parse_fixture, strict_json
from .simulator import PaperEngine

MAX_RECEIPT_BYTES = 128 * 1024
SCOPE = ("Offline fixture-only paper simulation; supplied quotes and capacities are not independently "
         "authenticated market data. No network, broker, live orders, actual fill quality or "
         "investment performance claims.")


def load_fixture(path: Path, expected_sha256: str) -> Fixture:
    raw = read_bounded(path, MAX_FIXTURE_BYTES)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("fixture file differs from independent SHA-256 pin")
    fixture = parse_fixture(strict_json(raw))
    if raw not in {canonical(fixture.document()), canonical(fixture.document())+b"\n"}:
        raise ValueError("fixture must be exact canonical representation")
    return fixture


def replay(fixture: Fixture) -> dict:
    source = offline_source("offline-paper", fixture)
    events = source.events()
    engine = PaperEngine(fixture.instruments, fixture.policy)
    # At most 24 aggregate snapshots; no order IDs, symbols, prices, or raw events.
    n = len(events)
    checkpoints = {max(1, (i*n+23)//24) for i in range(1, 25)}
    trajectory = []
    for i, event in enumerate(events, 1):
        engine.apply(event)
        if i in checkpoints:
            summary = engine.summary()
            trajectory.append({"event_ordinal": i, "cash_cents": summary["ending_cash_cents"],
                               "reserved_cash_cents": summary["reserved_cash_cents"],
                               "bid_nav_cents": summary["ending_bid_nav_cents"],
                               "filled_lots": summary["filled_lots"], "fees_cents": summary["fees_cents"],
                               "open_orders": summary["states"]["open"]+summary["states"]["partial"],
                               "halted": summary["halted"]})
    body = {"schema": "quantai.paper.receipt.v1", "mode": "offline-paper", "scope": SCOPE,
            "fixture_sha256": digest(fixture.document()), "summary": engine.summary(), "trajectory": trajectory}
    stack = [body]
    while stack:
        item = stack.pop()
        if type(item) is int and abs(item) > MAX_SAFE_INTEGER:
            raise ArithmeticError("receipt integer exceeds exact browser range")
        if type(item) is dict:
            stack.extend(item.values())
        elif type(item) is list:
            stack.extend(item)
    return {**body, "receipt_sha256": digest(body)}


def receipt_bytes(fixture: Fixture) -> bytes:
    raw = canonical(replay(fixture))+b"\n"
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("paper receipt exceeds bound")
    return raw


def verify_receipt(path: Path, fixture: Fixture, expected_sha256: str) -> dict:
    raw = read_bounded(path, MAX_RECEIPT_BYTES)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("receipt file differs from independent SHA-256 pin")
    if raw != receipt_bytes(fixture):
        raise ValueError("receipt differs from independent fixture replay")
    return strict_json(raw)
