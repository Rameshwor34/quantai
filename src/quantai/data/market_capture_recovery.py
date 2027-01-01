"""Local disaster-recovery rehearsal for *declared fictional* capture archives.

No external-data copy, retention extension, cloud backup or automatic restore.
An independently retained head and backup SHA-256 are required; neither proves
source authenticity. Recovery preserves raw batch bytes plus capture metadata.
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import tempfile
from pathlib import Path

from quantai.data import market_capture_store as store

SCHEMA = "quantai-market-capture-backup-v1"
MAX_BACKUP_BYTES = 6 * 1024 * 1024
ROW_KEYS = {"batch_no", "previous_head", "raw_sha256", "head_sha256",
            "rights_scope", "captured_at_utc", "raw_base64"}


def _record(row: tuple) -> dict:
    n, previous, raw_sha, head, scope, captured, raw = row
    return {"batch_no": n, "previous_head": previous, "raw_sha256": raw_sha,
            "head_sha256": head, "rights_scope": scope, "captured_at_utc": captured,
            "raw_base64": base64.b64encode(raw).decode("ascii")}


def _receipt(head: str, rows: list[tuple], payload: bytes, status: str) -> dict:
    return {"schema": SCHEMA, "status": status, "head_sha256": head,
            "backup_sha256": store.digest(payload), "backup_bytes": len(payload),
            "batch_count": len(rows), "raw_bytes": sum(len(r[6]) for r in rows),
            "scope": "local declared fictional recovery only; no external rights or durability guarantee"}


def backup_generated(path: Path, *, expected_head: str) -> tuple[dict, bytes]:
    """Read one verified SQLite transaction; never copy an unverified database file."""
    with store._open(path, writable=False) as conn:
        _, rows, head = store._verified(conn, expected_head)
        store.require(all(r[4] == store.RIGHTS[0] for r in rows),
                      "external rights scope: no backup admitted")
        payload = store.canonical({"schema": SCHEMA, "head_sha256": head,
                                   "batches": [_record(row) for row in rows]})
        store.require(len(payload) <= MAX_BACKUP_BYTES, "backup exceeds bound")
        return _receipt(head, rows, payload, "backup_verified"), payload


def _parse_backup(payload: bytes, expected_head: str, expected_backup_sha256: str) -> list[tuple]:
    store.require(type(payload) is bytes and 0 < len(payload) <= MAX_BACKUP_BYTES,
                  "invalid bounded backup")
    store.require(store.digest(payload) == store.match(expected_backup_sha256, store.SHA, "backup digest"),
                  "independent backup digest mismatch")
    store.match(expected_head, store.SHA, "archive head")
    try:
        obj = json.loads(payload.decode("ascii"), object_pairs_hook=store._object,
                         parse_constant=store._bad_constant)
        store.require(store.canonical(obj) == payload, "noncanonical backup")
    except (UnicodeError, ValueError, RecursionError, TypeError, OverflowError):
        raise ValueError("invalid canonical backup JSON") from None
    envelope = store.exact_keys(obj, {"schema", "head_sha256", "batches"})
    store.require(envelope["schema"] == SCHEMA and envelope["head_sha256"] == expected_head,
                  "backup schema or expected head mismatch")
    batches = envelope["batches"]
    store.require(type(batches) is list and len(batches) <= store.MAX_BATCHES, "backup batch count")
    rows = []
    total = 0
    head = store.GENESIS
    for number, item in enumerate(batches, 1):
        row = store.exact_keys(item, ROW_KEYS)
        store.require(type(row["batch_no"]) is int and row["batch_no"] == number,
                      "invalid backup ordinal")
        store.require(row["rights_scope"] == store.RIGHTS[0], "external rights scope: no restore admitted")
        store.require(row["previous_head"] == head, "broken backup predecessor")
        raw_sha = store.match(row["raw_sha256"], store.SHA, "raw digest")
        captured = row["captured_at_utc"]
        store.stamp(captured)
        encoded = row["raw_base64"]
        store.require(type(encoded) is str and 0 < len(encoded) <= 4 * ((store.MAX_TAPE_BYTES + 2) // 3),
                      "invalid bounded base64")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("invalid backup base64") from None
        store.require(base64.b64encode(raw).decode("ascii") == encoded and 0 < len(raw) <= store.MAX_TAPE_BYTES,
                      "noncanonical or oversized raw batch")
        total += len(raw)
        store.require(total <= store.MAX_RAW_BYTES and store.digest(raw) == raw_sha,
                      "invalid raw byte budget or digest")
        previous = head
        head = store._chain_head(number, previous, raw_sha, store.RIGHTS[0], captured)
        store.require(row["head_sha256"] == head, "backup chain digest mismatch")
        rows.append((number, previous, raw_sha, head, store.RIGHTS[0], captured, raw))
    store.require(head == expected_head, "backup frontier mismatch")
    return rows


def restore_generated(destination: Path, payload: bytes, *, expected_head: str,
                      expected_backup_sha256: str) -> dict:
    """Rebuild a new private DB, verify the complete replay chain, then publish once.

    Existing files, directories and dangling symlinks are never replaced. The
    temporary database lives on the destination filesystem; atomic hard-link
    publication is required rather than falling back to a partial file copy.
    """
    rows = _parse_backup(payload, expected_head, expected_backup_sha256)
    if os.path.lexists(destination):
        raise FileExistsError("restore destination already exists")
    with tempfile.TemporaryDirectory(prefix=".quantai-recovery-", dir=destination.parent) as directory:
        staged = Path(directory) / "restored.sqlite"
        store.initialize(staged)
        with store._open(staged, writable=True) as conn:
            conn.executemany("INSERT INTO capture_batch VALUES (?,?,?,?,?,?,?)", rows)
            _, verified, head = store._verified(conn, expected_head)
            store.require(verified == rows, "restored rows disagree")
            store.require(conn.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                          "restored SQLite quick check failed")
        # Re-open after commit and compare the complete portable snapshot.
        receipt, reconstructed = backup_generated(staged, expected_head=expected_head)
        store.require(reconstructed == payload, "restored backup bytes disagree")
        with staged.open("rb") as file:
            os.fsync(file.fileno())
        os.link(staged, destination)
    return {**receipt, "status": "restored_new_archive"}
