from __future__ import annotations

import base64
import json
import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from quantai.data import market_capture_recovery as recovery
from quantai.data import market_capture_store as store
from quantai.data.market_source_rights import BOUND_PREFIX

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = "2026-01-02T12:00:20Z"


def raw_tape(sequence, second, ticks):
    return json.dumps({"schema": store.SCHEMA, "session": "recovery-demo",
        "declaredMaxAgeSeconds": 10, "instruments": [
            {"id": "X", "market": "us_equity", "display": "Fictional",
             "venue": "DEMO", "source": "GENERATED", "kind": "trade", "unit": "USD",
             "decimals": 2, "firstSequence": 1}],
        "events": [{"instrument": "X", "sequence": sequence,
                    "eventUtc": f"2026-01-02T12:00:{second:02}Z",
                    "receivedUtc": f"2026-01-02T12:00:{second:02}Z",
                    "priceTicks": ticks}]}, indent=2).encode() + b"\n"


@pytest.fixture
def archive(tmp_path):
    path = tmp_path / "source.sqlite"
    store.initialize(path)
    head = store.GENESIS
    raws = [raw_tape(1, 1, "100"), raw_tape(3, 3, "105"), raw_tape(2, 5, "103")]
    for raw, capture in zip(raws, (CAPTURE, "2026-01-02T12:00:21Z", "2026-01-02T12:00:22Z"), strict=True):
        head = store.append(path, raw, expected_raw_sha256=store.digest(raw),
                            expected_head=head, rights_scope=store.RIGHTS[0],
                            captured_at_utc=capture)["head_sha256"]
    return path, head, raws


def generate(archive):
    path, head, _ = archive
    receipt, payload = recovery.backup_generated(path, expected_head=head)
    return receipt, payload


def restore(path, payload, head, pin=None):
    return recovery.restore_generated(path, payload, expected_head=head,
                                      expected_backup_sha256=pin if pin is not None else store.digest(payload))


def test_exact_recovery_and_replay_after_loss(archive, tmp_path):
    source, head, raws = archive
    before = {}
    for clock in store.CLOCKS:
        for second in (0, 1, 3, 5, 20, 21, 22, 59):
            cut = f"2026-01-02T12:00:{second:02}Z"
            before[clock, cut] = store.replay(source, expected_head=head, cutoff_utc=cut, clock=clock)
    receipt, payload = generate(archive)
    assert receipt["raw_bytes"] == sum(map(len, raws))
    assert receipt["backup_sha256"] == store.digest(payload)
    assert generate(archive) == (receipt, payload)
    source.unlink()  # Only the disposable generated test database.
    target = tmp_path / "recovered.sqlite"
    assert restore(target, payload, head)["status"] == "restored_new_archive"
    with sqlite3.connect(target) as conn:
        assert conn.execute("SELECT raw_bytes FROM capture_batch ORDER BY batch_no").fetchall() == [(r,) for r in raws]
    for (clock, cut), expected in before.items():
        assert store.replay(target, expected_head=head, cutoff_utc=cut, clock=clock) == expected
    assert recovery.backup_generated(target, expected_head=head)[1] == payload
    # Restored database remains appendable with the original compare-and-append head.
    raw = raw_tape(4, 7, "107")
    assert store.append(target, raw, expected_raw_sha256=store.digest(raw), expected_head=head,
                        rights_scope=store.RIGHTS[0], captured_at_utc="2026-01-02T12:00:23Z")["batch_count"] == 4


def test_genesis(tmp_path):
    path = tmp_path / "empty.sqlite"
    store.initialize(path)
    receipt, payload = recovery.backup_generated(path, expected_head=store.GENESIS)
    assert receipt["batch_count"] == 0
    dest = tmp_path / "new.sqlite"
    assert restore(dest, payload, store.GENESIS)["batch_count"] == 0
    assert recovery.backup_generated(dest, expected_head=store.GENESIS)[1] == payload


def test_stale_and_wrong_pins(archive, tmp_path):
    path, head, _ = archive
    _, payload = generate(archive)
    dest = tmp_path / "new.sqlite"
    with pytest.raises(ValueError, match="head mismatch"):
        recovery.backup_generated(path, expected_head=store.GENESIS)
    with pytest.raises(ValueError, match="backup digest mismatch"):
        restore(dest, payload, head, "a" * 64)
    with pytest.raises(ValueError, match="expected head mismatch"):
        restore(dest, payload, store.GENESIS)
    assert not dest.exists()


@pytest.mark.parametrize("mutate", [
    lambda o: o.update(schema="bad"),
    lambda o: o["batches"].reverse(),
    lambda o: o["batches"].pop(),
    lambda o: o["batches"][0].update(batch_no=True),
    lambda o: o["batches"][0].update(raw_base64="@@@@"),
    lambda o: o["batches"][0].update(raw_base64=base64.b64encode(b"evil").decode()),
    lambda o: o["batches"][0].update(raw_sha256="f" * 64),
    lambda o: o["batches"][0].update(head_sha256="f" * 64),
    lambda o: o["batches"][0].update(previous_head="f" * 64),
    lambda o: o["batches"][0].update(captured_at_utc="2026-02-30T12:00:20Z"),
    lambda o: o["batches"][0].update(rights_scope=store.RIGHTS[1]),
    lambda o: o["batches"][0].update(extra=0),
    lambda o: o.update(batches=o["batches"] * 43),
])
def test_semantic_corruption_with_recomputed_backup_hash(archive, tmp_path, mutate):
    _, head, _ = archive
    _, payload = generate(archive)
    obj = json.loads(payload)
    mutate(obj)
    target = tmp_path / "new.sqlite"
    with pytest.raises(ValueError):
        restore(target, store.canonical(obj), head)
    assert not target.exists()
    assert not list(tmp_path.glob(".quantai-recovery-*"))


@pytest.mark.parametrize("payload", [
    b"", b" " * (recovery.MAX_BACKUP_BYTES + 1), b"\xff",
    b'{"schema":"x","schema":"x"}', b'{"__proto__":{}}', b'{"x":NaN}',
])
def test_malformed_backup(payload, tmp_path):
    with pytest.raises(ValueError):
        restore(tmp_path / "new.sqlite", payload, store.GENESIS)


def test_noncanonical_bytes(archive, tmp_path):
    _, head, _ = archive
    _, payload = generate(archive)
    with pytest.raises(ValueError, match="canonical"):
        restore(tmp_path / "new.sqlite", payload + b"\n", head)


@pytest.mark.parametrize("scope", [store.RIGHTS[1], BOUND_PREFIX + "a" * 64])
def test_external_scope_with_valid_chain_refused(tmp_path, scope):
    path = tmp_path / "external.sqlite"
    store.initialize(path)
    raw = raw_tape(1, 1, "100")
    sha = store.digest(raw)
    head = store._chain_head(1, store.GENESIS, sha, scope, CAPTURE)
    row = (1, store.GENESIS, sha, head, scope, CAPTURE, raw)
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO capture_batch VALUES (?,?,?,?,?,?,?)", row)
    with pytest.raises(ValueError, match="external rights"):
        recovery.backup_generated(path, expected_head=head)
    envelope = store.canonical({"schema": recovery.SCHEMA, "head_sha256": head,
                                "batches": [recovery._record(row)]})
    with pytest.raises(ValueError, match="external rights"):
        restore(tmp_path / "new.sqlite", envelope, head)


def test_valid_chain_but_invalid_tape_withheld(tmp_path):
    raw = b"{}"
    sha = store.digest(raw)
    head = store._chain_head(1, store.GENESIS, sha, store.RIGHTS[0], CAPTURE)
    row = (1, store.GENESIS, sha, head, store.RIGHTS[0], CAPTURE, raw)
    payload = store.canonical({"schema": recovery.SCHEMA, "head_sha256": head,
                               "batches": [recovery._record(row)]})
    dest = tmp_path / "new.sqlite"
    with pytest.raises(ValueError):
        restore(dest, payload, head)
    assert not dest.exists()
    assert not list(tmp_path.glob(".quantai-recovery-*"))


def test_source_tampering_refused(archive):
    path, head, _ = archive
    with sqlite3.connect(path) as conn:
        conn.execute("DROP TRIGGER capture_no_update")
        conn.execute("UPDATE capture_batch SET raw_bytes = X'00' WHERE batch_no=1")
        conn.execute(store.UPDATE_TRIGGER)
    with pytest.raises(ValueError, match="raw bytes digest mismatch"):
        recovery.backup_generated(path, expected_head=head)


def test_existing_file_and_symlink_never_replaced(archive, tmp_path):
    _, head, _ = archive
    _, payload = generate(archive)
    dest = tmp_path / "new.sqlite"
    dest.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        restore(dest, payload, head)
    assert dest.read_bytes() == b"existing"
    dest.unlink()
    try:
        dest.symlink_to(tmp_path / "missing")
    except OSError:
        pytest.skip("symlink creation unavailable")
    with pytest.raises(FileExistsError):
        restore(dest, payload, head)
    assert dest.is_symlink() and not dest.exists()


def test_link_failure_leaves_no_partial_output(archive, tmp_path, monkeypatch):
    _, head, _ = archive
    _, payload = generate(archive)
    dest = tmp_path / "new.sqlite"
    def fail(*_):
        raise OSError("simulated filesystem failure")
    monkeypatch.setattr(os, "link", fail)
    with pytest.raises(OSError):
        restore(dest, payload, head)
    assert not dest.exists()
    assert not list(tmp_path.glob(".quantai-recovery-*"))


def test_concurrent_exclusive_publish(archive, tmp_path):
    _, head, _ = archive
    _, payload = generate(archive)
    dest = tmp_path / "new.sqlite"
    def attempt(_):
        try:
            return restore(dest, payload, head)["status"]
        except FileExistsError:
            return "already_exists"
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(attempt, range(2))) == ["already_exists", "restored_new_archive"]
    assert recovery.backup_generated(dest, expected_head=head)[1] == payload


def test_cli_roundtrip(archive, tmp_path):
    source, head, _ = archive
    backup = tmp_path / "recovery.json"
    target = tmp_path / "restored.sqlite"
    def cli(*args):
        return subprocess.run([sys.executable, str(ROOT / "scripts/review_market_capture.py"), *map(str, args)],
                              capture_output=True, text=True, check=False)
    original = cli("backup-generated", "--db", source, "--expected-head", head, "--out", backup)
    assert original.returncode == 0, original.stderr
    pin = json.loads(original.stdout)["backup_sha256"]
    assert cli("backup-generated", "--db", source, "--expected-head", head, "--out", backup).returncode == 2
    assert cli("restore-generated", "--db", target, "--source", backup, "--expected-head", head,
               "--expected-backup-sha256", "0" * 64).returncode == 2
    assert not target.exists()
    result = cli("restore-generated", "--db", target, "--source", backup, "--expected-head", head,
                 "--expected-backup-sha256", pin)
    assert result.returncode == 0 and json.loads(result.stdout)["status"] == "restored_new_archive"
    assert recovery.backup_generated(target, expected_head=head)[1] == backup.read_bytes()

def test_maximum_raw_budget_recovery(tmp_path):
    source = tmp_path / "boundary.sqlite"
    store.initialize(source)
    template = json.loads(raw_tape(1, 1, "100"))
    start = datetime(2026, 1, 2, 12, tzinfo=UTC)
    head = store.GENESIS
    rows = []
    for i in range(store.MAX_BATCHES):
        events = []
        first = i * store.MAX_EVENTS // store.MAX_BATCHES
        end = (i + 1) * store.MAX_EVENTS // store.MAX_BATCHES
        for j in range(first, end):
            stamp = (start + timedelta(seconds=j)).isoformat().replace("+00:00", "Z")
            events.append({**template["events"][0], "sequence": j + 1,
                           "eventUtc": stamp, "receivedUtc": stamp})
        raw = store.canonical({**template, "events": events})
        raw += b" " * (store.MAX_RAW_BYTES // store.MAX_BATCHES - len(raw))
        sha = store.digest(raw)
        previous = head
        head = store._chain_head(i + 1, previous, sha, store.RIGHTS[0], stamp)
        rows.append((i + 1, previous, sha, head, store.RIGHTS[0], stamp, raw))
    with sqlite3.connect(source) as conn:
        conn.executemany("INSERT INTO capture_batch VALUES (?,?,?,?,?,?,?)", rows)
    receipt, payload = recovery.backup_generated(source, expected_head=head)
    assert receipt["raw_bytes"] == store.MAX_RAW_BYTES
    assert receipt["batch_count"] == store.MAX_BATCHES
    assert len(payload) <= recovery.MAX_BACKUP_BYTES
    target = tmp_path / "boundary-restored.sqlite"
    assert restore(target, payload, head)["raw_bytes"] == store.MAX_RAW_BYTES
    assert recovery.backup_generated(target, expected_head=head)[1] == payload
    restored = store.replay(target, expected_head=head, cutoff_utc=rows[-1][5])
    assert restored[0]["events"] == store.MAX_EVENTS
    assert restored == store.replay(source, expected_head=head, cutoff_utc=rows[-1][5])
