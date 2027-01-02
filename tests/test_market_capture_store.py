from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from quantai.data import market_capture_store as store

CAPTURE = "2026-01-02T12:00:20Z"
ROOT = Path(__file__).resolve().parents[1]


def ts(second: int) -> str:
    return f"2026-01-02T12:00:{second:02d}Z"


def tape(*rows: tuple[int, int, int, str]) -> dict:
    """Rows are sequence, event second, receipt second, exact ticks."""
    return {"schema": store.SCHEMA, "session": "local-demo", "declaredMaxAgeSeconds": 10,
            "instruments": [{"id": "DEMO-X", "market": "us_equity", "display": "Fictional stock",
                             "venue": "DEMO", "source": "GENERATED", "kind": "trade", "unit": "USD",
                             "decimals": 2, "firstSequence": 1}],
            "events": [{"instrument": "DEMO-X", "sequence": n, "eventUtc": ts(e),
                        "receivedUtc": ts(r), "priceTicks": p} for n, e, r, p in rows]}


def add(db: Path, value: dict, head: str = store.GENESIS, capture: str = CAPTURE, **kwargs):
    raw = store.canonical(value)
    return store.append(db, raw, expected_raw_sha256=kwargs.pop("expected_raw_sha256", store.digest(raw)),
                        expected_head=head, rights_scope=kwargs.pop("rights_scope", store.RIGHTS[0]),
                        captured_at_utc=capture, **kwargs)


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "data.sqlite"
    assert store.initialize(p)["head_sha256"] == store.GENESIS
    return p


def test_reopen_and_exact_prefix(db):
    a = tape((1, 1, 2, "12345"), (2, 3, 4, "12346"))
    b = tape((2, 3, 5, "12346"), (3, 5, 6, "12500"))
    x = add(db, a)
    assert x["status"] == "appended" and x["batch_count"] == 1
    y = add(db, b, x["head_sha256"], ts(21))
    assert y["event_count"] == 4 and y["head_sha256"] != x["head_sha256"]
    # Receipt-only mode requires explicit opt-in; the future append cannot alter prior price history.
    early, raw = store.replay(db, expected_head=y["head_sha256"], cutoff_utc=ts(4),
                              clock="retrospective_declared_receipt")
    assert store.parse_tape(raw) == a and early["rows_withheld"] == 2
    assert early["export_sha256"] == store.digest(raw)
    strict, raw = store.replay(db, expected_head=y["head_sha256"], cutoff_utc=ts(4))
    assert strict["status"] == "no_admitted_capture" and raw is None
    strict, raw = store.replay(db, expected_head=y["head_sha256"], cutoff_utc=CAPTURE)
    assert store.parse_tape(raw) == a and strict["admitted_batches"] == 1
    full, raw = store.replay(db, expected_head=y["head_sha256"], cutoff_utc=ts(21))
    assert full["events"] == 4 and full["state_counts"] == {"stale": 1}
    assert store.replay_state(store.parse_tape(raw), ts(6))[0]["duplicates"] == 1
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT raw_bytes FROM capture_batch ORDER BY batch_no").fetchall() == [
            (store.canonical(a),), (store.canonical(b),)]


def test_expected_heads_and_idempotence(db):
    a = tape((1, 1, 2, "12345"))
    x = add(db, a)
    assert add(db, a, x["head_sha256"])["status"] == "already_present"
    with pytest.raises(ValueError, match="head mismatch"):
        add(db, a)
    with pytest.raises(ValueError, match="conflicting metadata"):
        add(db, a, x["head_sha256"], ts(21))
    with pytest.raises(ValueError, match="raw digest mismatch"):
        add(db, a, x["head_sha256"], expected_raw_sha256="a" * 64)
    with pytest.raises(ValueError, match="head mismatch"):
        store.replay(db, expected_head=store.GENESIS, cutoff_utc=CAPTURE)
    with pytest.raises(FileExistsError):
        store.initialize(db)


@pytest.mark.parametrize("mutate,reason", [
    (lambda x: x.update(session="different"), "declaration changed"),
    (lambda x: x["instruments"][0].update(source="OTHER"), "declaration changed"),
    (lambda x: x["instruments"][0].update(unit="NPR"), "declaration changed"),
    (lambda x: x["events"][0].update(receivedUtc=ts(2), eventUtc=ts(1)), "overlaps"),
    (lambda x: x["events"][0].update(receivedUtc=ts(1), eventUtc=ts(1)), "overlaps"),
    (lambda x: x["events"][0].update(receivedUtc=ts(25)), "capture before"),
    (lambda x: x.update(events=[]), "empty batch"),
])
def test_append_failure_rolls_back(db, mutate, reason):
    x = add(db, tape((1, 1, 2, "1")))
    b = tape((2, 3, 4, "2"))
    mutate(b)
    with pytest.raises(ValueError, match=reason):
        add(db, b, x["head_sha256"])
    receipt, raw = store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)
    assert receipt["batch_count"] == 1 and store.parse_tape(raw)["events"][0]["priceTicks"] == "1"


def test_capture_clock_and_rights(db):
    x = add(db, tape((1, 1, 2, "1")))
    b = tape((2, 3, 4, "2"))
    with pytest.raises(ValueError, match="rights or capture"):
        add(db, b, x["head_sha256"], rights_scope=store.RIGHTS[1])
    with pytest.raises(ValueError, match="rights or capture"):
        add(db, b, x["head_sha256"], ts(19))


@pytest.mark.parametrize("bad", [
    b'{"schema":"x","schema":"x"}',
    b'{"__proto__":{}}',
    b'{"schema":NaN}',
    b'\xff',
    b" " * (store.MAX_TAPE_BYTES + 1),
])
def test_strict_payload_rejection(bad):
    with pytest.raises(ValueError):
        store.parse_tape(bad)


@pytest.mark.parametrize("field,value", [
    ("priceTicks", 12), ("priceTicks", "0"), ("priceTicks", "0001"),
    ("priceTicks", "9999999999999999"), ("sequence", True), ("sequence", 2**53-1),
    ("sequence", 1.2), ("eventUtc", "2026-02-30T12:00:00Z"), ("eventUtc", ts(5)),
    ("receivedUtc", "2026-01-02T12:00:02+00:00"),
])
def test_invalid_event(field, value):
    a = tape((1, 1, 2, "1"))
    a["events"][0][field] = value
    with pytest.raises(ValueError):
        store.parse_tape(store.canonical(a))


def test_precision_parse_and_calendar():
    a = tape((1, 1, 2, "1"))
    raw = store.canonical(a).replace(b'"sequence":1', b'"sequence":1.0')
    assert store.parse_tape(raw) == a
    with pytest.raises(ValueError):
        store.parse_tape(raw.replace(b'1.0', b'1.00000000000000001'))


def test_anomalies_are_not_removed(db):
    a = tape((1, 1, 2, "1"), (3, 3, 4, "3"))
    x = add(db, a)
    b = tape((2, 2, 5, "2"), (4, 5, 6, "4"))
    y = add(db, b, x["head_sha256"], ts(21))
    receipt, raw = store.replay(db, expected_head=y["head_sha256"], cutoff_utc=ts(21))
    assert receipt["state_counts"] == {"sequence_gap": 1}
    state = store.replay_state(store.parse_tape(raw), ts(21))[0]
    assert (state["eligible"], state["withheld"], state["missingMinimum"]) == (4, 3, 1)
    assert state["accepted"] == a["events"][:1]


def test_append_guards_and_raw_tampering(db):
    x = add(db, tape((1, 1, 2, "1")))
    # Normal SQL writes are blocked; a hostile local editor can drop a trigger, so verify separately.
    with sqlite3.connect(db) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE capture_batch SET raw_bytes = X'00'")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM capture_batch")
        row = conn.execute("SELECT * FROM capture_batch").fetchone()
        with pytest.raises(sqlite3.IntegrityError, match="append-only archive frontier"):
            conn.execute("INSERT OR REPLACE INTO capture_batch VALUES (?,?,?,?,?,?,?)", row)
        with pytest.raises(sqlite3.IntegrityError, match="append-only archive frontier"):
            conn.execute("INSERT OR REPLACE INTO capture_batch VALUES (?,?,?,?,?,?,?)", (2, *row[1:]))
        conn.execute("DROP TRIGGER capture_no_update")
        conn.execute("UPDATE capture_batch SET raw_bytes = X'00'")
        conn.execute(store.UPDATE_TRIGGER)
    with pytest.raises(ValueError, match="raw bytes digest mismatch"):
        store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)


def test_schema_change_and_truncated_chain(db):
    x = add(db, tape((1, 1, 2, "1")))
    y = add(db, tape((2, 3, 4, "2")), x["head_sha256"], ts(21))
    with sqlite3.connect(db) as conn:
        conn.execute("DROP TRIGGER capture_no_delete")
        conn.execute("DELETE FROM capture_batch WHERE batch_no=2")
    with pytest.raises(ValueError, match="unexpected archive schema"):
        store.replay(db, expected_head=y["head_sha256"], cutoff_utc=CAPTURE)
    with sqlite3.connect(db) as conn:
        conn.execute(store.DELETE_TRIGGER)
    with pytest.raises(ValueError, match="expected archive head mismatch"):
        store.replay(db, expected_head=y["head_sha256"], cutoff_utc=CAPTURE)


def test_concurrent_expected_head_cas(db):
    a = add(db, tape((1, 1, 2, "1")))
    def attempt(p):
        try:
            return add(db, tape((2, 3, 4, p)), a["head_sha256"], ts(21))
        except ValueError as exc:
            return str(exc)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, ["2", "3"]))
    winner = next(r for r in results if isinstance(r, dict))
    assert results.count("expected archive head mismatch") == 1
    receipt, _ = store.replay(db, expected_head=winner["head_sha256"], cutoff_utc=ts(21))
    assert receipt["batch_count"] == 2


def test_bounded_combined_capture(db, monkeypatch):
    monkeypatch.setattr(store, "MAX_EVENTS", 3)
    x = add(db, tape((1, 1, 2, "1"), (2, 2, 3, "2")))
    with pytest.raises(ValueError, match="combined"):
        add(db, tape((3, 3, 4, "3"), (4, 4, 5, "4")), x["head_sha256"], ts(21))
    assert store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)[0]["events"] == 2


def test_cli_end_to_end_read_only_and_export(tmp_path):
    script = ROOT / "scripts/review_market_capture.py"
    db, source, exported = (tmp_path / name for name in ("capture.sqlite", "source.json", "copy.json"))
    raw = store.canonical(tape((1, 1, 2, "12345")))
    source.write_bytes(raw)
    def cli(*args, rc=0):
        p = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, check=False)
        assert p.returncode == rc, p.stderr
        return json.loads(p.stdout)
    h = cli("init", "--db", db)["head_sha256"]
    h = cli("append", "--db", db, "--source", source, "--expected-head", h,
            "--expected-raw-sha256", store.digest(raw), "--rights-scope", store.RIGHTS[0],
            "--captured-at-utc", CAPTURE)["head_sha256"]
    before = store.digest(db.read_bytes())
    args = ["replay", "--db", db, "--expected-head", h, "--cutoff-utc", CAPTURE]
    r = cli(*args, "--export-private-tape", exported)
    assert r["export_sha256"] == store.digest(exported.read_bytes()) and exported.read_bytes() == raw
    cli(*args, "--export-private-tape", exported, rc=2)
    assert store.digest(db.read_bytes()) == before
    assert cli("replay", "--db", db, "--expected-head", h, "--cutoff-utc", ts(19),
               "--export-private-tape", tmp_path / "future.json", rc=2)["status"] == "blocked"
    assert not (tmp_path / "future.json").exists()


def test_uncommitted_process_exit_preserves_committed_head(db):
    a = add(db, tape((1, 1, 2, "1")))
    b = store.canonical(tape((2, 3, 4, "2")))
    candidate = store._chain_head(2, a["head_sha256"], store.digest(b), store.RIGHTS[0], ts(21))
    # Force child to exit without COMMIT/normal connection cleanup, after SQL INSERT.
    code = """
import os, sqlite3, sys
p,prev,raw_sha,head,rights,captured,raw_hex=sys.argv[1:]
c=sqlite3.connect(p,isolation_level=None)
c.execute('PRAGMA synchronous=FULL')
c.execute('BEGIN IMMEDIATE')
c.execute('INSERT INTO capture_batch VALUES (?,?,?,?,?,?,?)',(2,prev,raw_sha,head,rights,captured,bytes.fromhex(raw_hex)))
assert c.execute('SELECT count(*) FROM capture_batch').fetchone()==(2,)
os._exit(17)
"""
    child = subprocess.run([sys.executable, "-c", code, str(db), a["head_sha256"], store.digest(b),
                            candidate, store.RIGHTS[0], ts(21), b.hex()], check=False)
    assert child.returncode == 17
    c = add(db, tape((2, 3, 4, "3")), a["head_sha256"], ts(21))
    assert c["head_sha256"] != candidate
    receipt, raw = store.replay(db, expected_head=c["head_sha256"], cutoff_utc=ts(21))
    assert receipt["batch_count"] == 2 and store.parse_tape(raw)["events"][-1]["priceTicks"] == "3"


def test_rewritten_valid_metadata_requires_original_pin(db):
    x = add(db, tape((1, 1, 2, "1")))
    changed_capture = ts(21)
    forged = store._chain_head(1, store.GENESIS, x["raw_sha256"], store.RIGHTS[0], changed_capture)
    with sqlite3.connect(db) as conn:
        conn.execute("DROP TRIGGER capture_no_update")
        conn.execute("UPDATE capture_batch SET captured_at_utc=?, head_sha256=?", (changed_capture, forged))
        conn.execute(store.UPDATE_TRIGGER)
    with pytest.raises(ValueError, match="expected archive head mismatch"):
        store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)
    # If the independent pin is replaced too, the hash chain cannot authenticate the capture.
    assert store.replay(db, expected_head=forged, cutoff_utc=ts(21))[0]["batch_count"] == 1


def test_raw_byte_pin_retains_whitespace_and_order(db):
    a = tape((1, 1, 2, "1"))
    raw = json.dumps(a, indent=2).encode("utf-8") + b"\n"
    x = store.append(db, raw, expected_raw_sha256=store.digest(raw), expected_head=store.GENESIS,
                     rights_scope=store.RIGHTS[0], captured_at_utc=CAPTURE)
    assert x["raw_sha256"] != store.digest(store.canonical(a))
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT raw_bytes FROM capture_batch").fetchone()[0] == raw
    _, exported = store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)
    assert exported == store.canonical(a)


def test_fixed_two_batch_generated_example(db):
    p = ROOT / "scripts" / "fixtures"
    a = (p / "market_capture_demo_batch_01.json").read_bytes()
    b = (p / "market_capture_demo_batch_02.json").read_bytes()
    x = store.append(db, a, expected_raw_sha256="37aa0af759fd8c1287f3961ec0a1ff414a2d93c1c38ef3fc1109ce9b421d1272",
                     expected_head=store.GENESIS, rights_scope=store.RIGHTS[0],
                     captured_at_utc="2026-01-02T12:00:47Z")
    assert x["head_sha256"] == "ba73b2493d28e8cb4c7acc4d999a15dbe0b1054397b9a5dcb3abf6dc116f72a2"
    y = store.append(db, b, expected_raw_sha256="11677081e7374434dd7707ae947488710db2aba36460ff20928653bc510f1baa",
                     expected_head=x["head_sha256"], rights_scope=store.RIGHTS[0],
                     captured_at_utc="2026-01-02T12:01:27Z")
    assert y["head_sha256"] == "5397d4e59ace894c2b3610669c7ec8238243d7a9201f387d63f24787d3c90279"
    r, out = store.replay(db, expected_head=y["head_sha256"], cutoff_utc="2026-01-02T12:01:27Z")
    assert r["events"] == 30 and r["state_counts"] == {"within_declared_age": 2, "stale": 1, "sequence_gap": 1}
    assert store.digest(out) == "ab96257c9d3236dc8b03f76855623c7b7ffc27ec762e2a3b487e5f4ebbb55ae4"


def test_combined_byte_bound_independent_of_each_batch(db, monkeypatch):
    a = tape((1, 1, 2, "1"))
    b = tape((2, 3, 4, "2"))
    cap = max(len(store.canonical(a)), len(store.canonical(b)))
    assert len(store.canonical({**a, "events": a["events"] + b["events"]})) > cap
    monkeypatch.setattr(store, "MAX_TAPE_BYTES", cap)
    x = add(db, a)
    with pytest.raises(ValueError, match="combined"):
        add(db, b, x["head_sha256"], ts(21))
    r, raw = store.replay(db, expected_head=x["head_sha256"], cutoff_utc=CAPTURE)
    assert r["batch_count"] == 1 and raw == store.canonical(a)
