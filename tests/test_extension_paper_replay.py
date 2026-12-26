"""Offline paper invariants, independent hand oracles and recovery controls."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.paper.adapter import offline_source
from quantai.paper.journal import append_prefix, create_journal, verify_journal, verify_journal_bytes
from quantai.paper.model import (
    Cancel,
    Fixture,
    Halt,
    Instrument,
    Policy,
    Quote,
    Submit,
    canonical,
    parse_fixture,
    strict_json,
)
from quantai.paper.orders import Order
from quantai.paper.replay import load_fixture, receipt_bytes, replay, verify_receipt
from quantai.paper.simulator import PaperEngine

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT/"scripts/fixtures/paper_demo.json"
PIN = "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a"


def stamp(n):
    return f"2026-01-01T09:00:{n:02d}Z"


def quote(n, *, event=None, bid=995, ask=1000, bc=100, ac=100, symbol="ABC"):
    return Quote(symbol, stamp(n if event is None else event), stamp(n), bid, ask, bc, ac)


def submit(n, order="o1", *, side="buy", lots=1, limit=1000, symbol="ABC", tif="GTC"):
    return Submit(order, stamp(n), symbol, side, lots, limit, tif)


def engine(**overrides):
    config = Policy(100_000, 2, 90_000, 100_000, 2, 8, 10, 10)
    return PaperEngine((Instrument("ABC", 1, 5, "USD"), Instrument("DEF", 1, 5, "USD")),
                       replace(config, **overrides))


def test_exact_fixture_contract_and_independent_pin():
    fixture = load_fixture(DEMO, PIN)
    assert len(fixture.events) == 18
    with pytest.raises(ValueError, match="pin"):
        load_fixture(DEMO, "0"*64)
    value = fixture.document()
    for change in ({"mode": "live"}, {"secret": "x"}, {"events": []}):
        with pytest.raises(ValueError):
            parse_fixture({**value, **change})
    with pytest.raises(ValueError):
        strict_json(b'{"a":1,"a":2}')
    with pytest.raises(ValueError):
        strict_json(b'{"a":NaN}')
    for bad in (True, 1.2, -1, 10**15):
        with pytest.raises(ValueError):
            replace(submit(1), lots=bad)
    with pytest.raises(ValueError):
        replace(submit(1), at="2026-01-01T09:00:01+00:00")
    with pytest.raises(ValueError):
        replace(quote(0), event_at=stamp(1))


def test_quote_later_event_clock_partial_fifo_and_hand_oracle():
    fixture = load_fixture(DEMO, PIN)
    e = PaperEngine(fixture.instruments, fixture.policy)
    actions = [e.apply(v) for v in fixture.events]
    assert [f["order_id"] for f in actions[3]["fills"]] == ["b1"]
    assert actions[3]["fills"][0]["lots"] == 2
    assert actions[5]["fills"] == [
        {"order_id": "b1", "symbol":"DEMO", "side":"buy", "lots":4,
         "price_cents":990,"gross_cents":3960,"fee_cents":8},
        {"order_id": "b2", "symbol":"DEMO", "side":"buy", "lots":2,
         "price_cents":990,"gross_cents":1980,"fee_cents":4}]
    summary = e.summary()
    assert summary["principal_buy_cents"] == 11900
    assert summary["principal_sell_cents"] == 6895
    assert summary["fees_cents"] == 38
    assert summary["ending_cash_cents"] == 94957
    assert e.ledger.holdings == {"DEMO": 5}
    assert summary["ending_bid_nav_cents"] == 99807
    assert summary["reserved_cash_cents"] == 0
    assert summary["cash_residual_cents"] == summary["max_position_residual_lots"] == 0
    assert summary["duplicate_commands"] == summary["expired_orders"] == 1
    assert summary["states"] == {"cancelled": 2, "expired": 1, "filled": 2, "open": 0,
                                 "partial": 0, "rejected": 2}
    assert summary["halted"] is True


def test_market_event_at_order_time_cannot_fill_even_observed_later():
    e = engine()
    e.apply(quote(0))
    e.apply(submit(1))
    assert not e.apply(quote(2, event=1))["fills"]
    assert e.apply(quote(3, event=2))["fills"][0]["lots"] == 1


def test_idempotent_duplicate_conflicting_command_and_clock_fail_without_mutation():
    e = engine()
    e.apply(quote(0))
    first = submit(1)
    e.apply(first)
    before = e.summary()
    assert e.apply(first)["result"] == "duplicate"
    after = e.summary()
    assert after["observations"] == before["observations"] + 1
    assert after["duplicate_commands"] == 1
    with pytest.raises(ValueError, match="conflicting"):
        e.apply(replace(first, lots=2))
    with pytest.raises(ValueError, match="clock"):
        e.apply(quote(1))
    with pytest.raises(ValueError, match="tick"):
        e.apply(quote(2, ask=1001))
    with pytest.raises(ValueError, match="unknown"):
        e.apply(quote(2, symbol="OTHER"))
    assert e.summary() == after


def test_cash_and_inventory_reservations_terminal_state():
    e = engine(initial_cash_cents=2004)
    e.apply(quote(0))
    assert e.apply(submit(1, lots=2))["result"] == "open"
    assert e.ledger.reserved_cash(e.orders.values()) == 2004
    assert e.apply(submit(2, "b2"))["reason"] == "insufficient_unreserved_cash"
    e.apply(quote(3, ac=1))
    assert e.orders["o1"].state == "partial"
    assert e.ledger.cash == e.ledger.reserved_cash(e.orders.values()) == 1002
    e.apply(Cancel("c1", stamp(4), "o1"))
    assert e.ledger.reserved_cash(e.orders.values()) == 0
    assert e.apply(submit(5, "s1", side="sell", limit=995))["result"] == "open"
    assert e.apply(submit(6, "s2", side="sell", limit=995))["reason"] == "insufficient_unreserved_lots"
    e.apply(quote(7))
    assert e.ledger.holdings["ABC"] == 0
    assert e.ledger.cash == 1995
    assert e.apply(Cancel("c2", stamp(8), "o1"))["result"] == "cancel_rejected"
    with pytest.raises(ValueError):
        e.orders["o1"].fill(1)
    with pytest.raises(ValueError):
        e.orders["s1"].close("cancelled", "invalid")


def test_expiry_cancel_halt_never_forces_liquidation():
    e = engine()
    e.apply(quote(0))
    e.apply(submit(1, lots=2))
    e.apply(quote(2, ac=1))
    e.apply(Halt("stop", stamp(3)))
    assert e.orders["o1"].state == "cancelled"
    assert e.ledger.holdings["ABC"] == 1
    assert not e.apply(quote(4))["fills"]
    assert e.apply(submit(5, "o2"))["reason"] == "paper_halted"
    assert e.ledger.holdings["ABC"] == 1


def test_notional_open_rate_position_and_gross_limits():
    e = engine(max_order_notional_cents=1500, max_open_orders=1,
               max_submissions_per_minute=3)
    e.apply(quote(0))
    assert e.apply(submit(1, lots=2))["reason"] == "order_notional_limit"
    e.apply(submit(2, "ok"))
    assert e.apply(submit(3, "too-many"))["reason"] == "open_order_limit"
    assert e.apply(submit(4, "too-fast"))["reason"] == "submission_rate_limit"
    e2 = engine(max_positions=1, max_gross_cents=1500)
    e2.apply(quote(0))
    e2.apply(quote(1, symbol="DEF"))
    e2.apply(submit(2))
    assert e2.apply(submit(3, "o2", symbol="DEF"))["reason"] == "position_limit"
    assert e2.apply(submit(4, "o3"))["reason"] == "gross_limit"


def test_stale_quotes_and_gross_at_fill_fail_closed():
    e = engine(max_quote_age_seconds=2, max_gross_cents=1500)
    e.apply(quote(0))
    e.apply(submit(1))
    # Market quote arrived late: no fill, despite market event > instruction.
    assert e.apply(quote(5, event=2))["result"] == "stale_quote"
    assert e.apply(submit(6, "new"))["reason"] == "missing_or_stale_quote"
    e.apply(quote(7, bid=995, ask=1000))
    assert e.ledger.holdings["ABC"] == 1
    # Holding mark ages; NAV is null instead of inventing current valuation.
    e.apply(quote(10, symbol="DEF"))
    assert e.summary()["ending_bid_nav_cents"] is None
    assert e.apply(submit(11, "other", symbol="DEF"))["reason"] == "missing_or_stale_exposure_mark"

    e2 = engine(max_gross_cents=2500)
    e2.apply(quote(0))
    e2.apply(submit(1))
    e2.apply(quote(2))
    e2.apply(quote(3, symbol="DEF"))
    e2.apply(submit(4, "def", symbol="DEF"))
    e2.apply(quote(5, bid=1995, ask=2000))
    assert e2.orders["def"].state == "open"
    assert not e2.apply(quote(6, symbol="DEF"))["fills"]
    assert e2.summary()["risk_blocked_buy_attempts"] == 1


def test_future_suffix_cannot_change_verified_prefix():
    fixture = load_fixture(DEMO, PIN)
    prefix = Fixture(fixture.instruments, fixture.policy, fixture.events[:7])
    a = replay(prefix)
    full = replay(fixture)
    assert len(full["trajectory"]) == len(fixture.events)
    assert a["trajectory"] == full["trajectory"][:7]
    assert a["summary"]["filled_lots"] == 12


def test_offline_adapter_rejects_nonpaper_mode():
    fixture = load_fixture(DEMO, PIN)
    assert offline_source("offline-paper", fixture).events() == fixture.events
    for mode in ("live", "http", "paper-broker", None):
        with pytest.raises(ValueError, match="offline-paper"):
            offline_source(mode, fixture)


def test_journal_partial_restart_full_roundtrip_and_no_overwrite(tmp_path):
    fixture = load_fixture(DEMO, PIN)
    a = tmp_path/"a.jsonl"
    b = tmp_path/"b.jsonl"
    assert create_journal(a, fixture)["records"] == 0
    with pytest.raises(FileExistsError):
        create_journal(a, fixture)
    partial = append_prefix(a, fixture, 7)
    assert partial["records"] == 7 and not partial["complete"]
    assert verify_journal(a, fixture) == partial
    final = append_prefix(a, fixture, len(fixture.events))
    assert final["records"] == 18 and final["complete"]
    assert append_prefix(a, fixture, 1) == final
    create_journal(b, fixture)
    assert append_prefix(b, fixture, len(fixture.events)) == final
    assert a.read_bytes() == b.read_bytes()


def test_journal_torn_tamper_wrong_pin_lock_never_clear(tmp_path):
    fixture = load_fixture(DEMO, PIN)
    path = tmp_path/"journal.jsonl"
    create_journal(path, fixture)
    append_prefix(path, fixture, 3)
    raw = path.read_bytes()
    with pytest.raises(ValueError):
        verify_journal_bytes(raw[:-1], fixture)
    with pytest.raises(ValueError):
        verify_journal_bytes(raw.replace(b'"bid_cents":990', b'"bid_cents":991', 1), fixture)
    different = Fixture(fixture.instruments, replace(fixture.policy, fee_cents_per_lot=3), fixture.events)
    with pytest.raises(ValueError, match="header"):
        verify_journal_bytes(raw, different)
    lock = tmp_path/"journal.jsonl.lock"
    lock.write_bytes(b"foreign lock")
    with pytest.raises(FileExistsError):
        append_prefix(path, fixture, 1)
    assert path.read_bytes() == raw and lock.read_bytes() == b"foreign lock"


def test_receipt_is_aggregate_only_and_deterministic(tmp_path):
    fixture = load_fixture(DEMO, PIN)
    raw = receipt_bytes(fixture)
    assert raw == receipt_bytes(fixture)
    assert b'"symbol"' not in raw and b'"command_id"' not in raw and b'"order_id"' not in raw
    assert len(strict_json(raw)["trajectory"]) <= 24
    path = tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin = hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path, fixture, pin)["mode"] == "offline-paper"
    tampered = strict_json(raw)
    tampered["summary"]["ending_cash_cents"] += 1
    raw2 = canonical(tampered)+b"\n"
    path.write_bytes(raw2)
    with pytest.raises(ValueError, match="replay"):
        verify_receipt(path, fixture, hashlib.sha256(raw2).hexdigest())


def test_cli_fresh_run_and_read_only_verify(tmp_path):
    out = tmp_path/"fresh"
    cmd = [sys.executable, "-I", "-B", str(ROOT/"scripts/paper_replay.py")]
    args = ["--fixture", str(DEMO), "--expected-fixture-sha256", PIN]
    proc = subprocess.run(cmd+["run", *args, "--out", str(out)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    path = out/"receipt.json"
    raw = path.read_bytes()
    pin = hashlib.sha256(raw).hexdigest()
    proc = subprocess.run(cmd+["verify", *args, "--receipt", str(path),
                              "--expected-receipt-sha256", pin], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    proc = subprocess.run(cmd+["run", *args, "--out", str(out)], capture_output=True, text=True, check=False)
    assert proc.returncode != 0 and path.read_bytes() == raw


def test_order_cannot_reject_partial():
    order = Order(submit(1, lots=3), 1)
    order.fill(1)
    with pytest.raises(ValueError):
        order.close("rejected", "bad")
    assert order.state == "partial" and order.remaining == 2


def test_cli_restart_finalize_and_incomplete_rejection(tmp_path):
    out = tmp_path/"restart"
    cmd = [sys.executable, "-I", "-B", str(ROOT/"scripts/paper_replay.py")]
    args = ["--fixture", str(DEMO), "--expected-fixture-sha256", PIN]
    proc = subprocess.run(cmd+["init", *args, "--out", str(out)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    jargs = ["--journal", str(out/"journal.jsonl")]
    proc = subprocess.run(cmd+["advance", *args, *jargs, "--count", "3"],
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    proc = subprocess.run(cmd+["finalize", *args, *jargs], capture_output=True, text=True, check=False)
    assert proc.returncode != 0 and not (out/"receipt.json").exists()
    proc = subprocess.run(cmd+["advance", *args, *jargs, "--count", "18"],
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    proc = subprocess.run(cmd+["finalize", *args, *jargs], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert (out/"receipt.json").read_bytes() == receipt_bytes(load_fixture(DEMO, PIN))


def test_journal_ordinary_invalid_prefix_retains_original_and_no_own_lock(tmp_path):
    fixture = load_fixture(DEMO, PIN)
    path = tmp_path/"bad.jsonl"
    path.write_bytes(b"not a valid journal\n")
    with pytest.raises(ValueError):
        append_prefix(path, fixture, 1)
    assert path.read_bytes() == b"not a valid journal\n"
    assert not path.with_name(path.name+".lock").exists()


def test_public_receipt_integer_envelope_bounds():
    from quantai.paper.model import MAX_EVENTS, MAX_LOTS, MAX_PRICE_CENTS, MAX_SAFE_INTEGER
    assert 2*MAX_EVENTS*MAX_LOTS*MAX_PRICE_CENTS + 10**12 < MAX_SAFE_INTEGER
    with pytest.raises(ValueError):
        replace(quote(0), ask_cents=MAX_PRICE_CENTS+1)
    with pytest.raises(ValueError):
        replace(submit(1), lots=MAX_LOTS+1)
