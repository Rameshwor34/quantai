"""Bounded local hash-chained fixture event journal, with explicit prefix recovery.

An independently pinned full fixture is required on every operation. This is a
cooperating-writer local integrity witness, not external trust, a hostile
filesystem sandbox, signatures, or a transactional power-loss guarantee.
"""
from __future__ import annotations

import hashlib
import os
import stat
from contextlib import contextmanager
from pathlib import Path

from .model import Fixture, canonical, digest, event_document, integer
from .simulator import PaperEngine

MAX_JOURNAL_BYTES = 16 * 1024 * 1024


def _checked_local_path(path: Path, *, exists: bool) -> Path:
    if not isinstance(path, Path):
        raise ValueError("explicit local path required")
    path = path.absolute()
    if str(path).startswith(("\\\\", "//")) or ".." in path.parts:
        raise ValueError("only explicit local paths supported")
    check = path if exists else path.parent
    for item in (check, *check.parents):
        st = item.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
            raise ValueError("symbolic/reparse paths not supported")
        if item != path and not stat.S_ISDIR(st.st_mode):
            raise ValueError("invalid parent directory")
    if exists and not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("regular local file required")
    return path


def read_bounded(path: Path, maximum: int) -> bytes:
    path = _checked_local_path(path, exists=True)
    before = path.lstat()
    if before.st_size > maximum:
        raise ValueError("local input exceeds byte bound")
    with path.open("rb") as stream:
        actual = os.fstat(stream.fileno())
        if not os.path.samestat(before, actual):
            raise ValueError("local input identity changed")
        data = stream.read(maximum+1)
        after = os.fstat(stream.fileno())
    if (len(data) > maximum or len(data) != before.st_size or actual.st_size != after.st_size
            or actual.st_mtime_ns != after.st_mtime_ns or not os.path.samestat(after, path.lstat())):
        raise ValueError("local input changed during read")
    return data


def _header(fixture: Fixture) -> dict:
    return {"schema": "quantai.paper.journal.v1", "mode": "offline-paper",
            "fixture_sha256": digest(fixture.document())}


def _record(previous: str, index: int, event) -> dict:
    body = {"ordinal": index, "previous_sha256": previous, "event": event_document(event)}
    return {**body, "record_sha256": digest(body)}


def _line(value: dict) -> bytes:
    return canonical(value)+b"\n"


def verify_journal_bytes(raw: bytes, fixture: Fixture) -> dict:
    """Return verified prefix metadata and reject torn or tampered records."""
    if type(raw) is not bytes or not raw or len(raw) > MAX_JOURNAL_BYTES or not raw.endswith(b"\n"):
        raise ValueError("invalid, oversized or incomplete journal")
    lines = raw.split(b"\n")[:-1]
    if not lines or len(lines) > len(fixture.events)+1:
        raise ValueError("invalid journal length")
    expected_header = _header(fixture)
    if lines[0] != canonical(expected_header):
        raise ValueError("journal header does not match pinned fixture")
    tip = digest(expected_header)
    engine = PaperEngine(fixture.instruments, fixture.policy)
    for i, line in enumerate(lines[1:], 1):
        value = _record(tip, i, fixture.events[i-1])
        # This byte equality checks canonical framing, event identity,
        # ordinal and complete predecessor linkage independently of input JSON.
        if line != canonical(value):
            raise ValueError("journal record does not match pinned fixture prefix")
        engine.apply(fixture.events[i-1])
        tip = value["record_sha256"]
    return {"records": len(lines)-1, "tip_sha256": tip, "journal_sha256": hashlib.sha256(raw).hexdigest(),
            "complete": len(lines)-1 == len(fixture.events)}


def verify_journal(path: Path, fixture: Fixture) -> dict:
    return verify_journal_bytes(read_bounded(path, MAX_JOURNAL_BYTES), fixture)


def create_journal(path: Path, fixture: Fixture) -> dict:
    path = _checked_local_path(path, exists=False)
    with path.open("xb") as stream:
        stream.write(_line(_header(fixture)))
        stream.flush()
        os.fsync(stream.fileno())
    return verify_journal(path, fixture)


@contextmanager
def _writer_lock(path: Path):
    lock = path.with_name(path.name+".lock")
    # Never clear an existing or stale lock. Clean up only this invocation's
    # cooperating lock, on normal return or an ordinary handled exception.
    with lock.open("xb") as stream:
        identity = os.fstat(stream.fileno())
        try:
            stream.write(b"quantai-paper-cooperating-writer\n")
            stream.flush()
            os.fsync(stream.fileno())
            yield
        finally:
            if not os.path.samestat(identity, lock.lstat()):
                raise ValueError("paper journal lock identity changed")
            stream.close()
            if not os.path.samestat(identity, lock.lstat()):
                raise ValueError("paper journal lock identity changed")
            lock.unlink()


def append_prefix(path: Path, fixture: Fixture, count: int) -> dict:
    """Verify prefix, then append at most count next fixture events.

    Validate entire proposed prefix before writing. A crash may leave a torn
    record and lock; verifier fails closed, no automatic repair/delete.
    """
    integer(count, "append count", 1, len(fixture.events))
    path = _checked_local_path(path, exists=True)
    with _writer_lock(path):
        raw = read_bounded(path, MAX_JOURNAL_BYTES)
        previous = verify_journal_bytes(raw, fixture)
        if previous["complete"]:
            return previous
        tip = previous["tip_sha256"]
        start = previous["records"]
        records = []
        for ordinal in range(start+1, min(start+count, len(fixture.events))+1):
            row = _record(tip, ordinal, fixture.events[ordinal-1])
            records.append(_line(row))
            tip = row["record_sha256"]
        addition = b"".join(records)
        expected = verify_journal_bytes(raw+addition, fixture)
        with path.open("r+b") as stream:
            before = os.fstat(stream.fileno())
            if not os.path.samestat(before, path.lstat()) or stream.read(MAX_JOURNAL_BYTES+1) != raw:
                raise ValueError("journal changed before append")
            stream.seek(0, os.SEEK_END)
            stream.write(addition)
            stream.flush()
            os.fsync(stream.fileno())
        result = verify_journal(path, fixture)
        if result != expected:
            raise ValueError("journal readback differs from verified append")
        return result
