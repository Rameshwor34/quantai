"""Private bounded append-only market capture archive; no feed or trading operations.

Raw JSON bytes are preserved. Independent expected-head receipts detect local rewriting
only to the extent callers preserve those pins outside this database. Clocks, source,
rights and sequence origins are operator declarations, never authenticated observations.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from quantai.data.market_source_rights import bound_scope, is_bound_scope

SCHEMA = "quantai.market-tape.v1"
CHAIN_SCHEMA = "quantai-market-capture-chain-v1"
RECEIPT_SCHEMA = "quantai-market-capture-replay-v1"
MAX_TAPE_BYTES = 384 * 1024
MAX_EVENTS = 1600
MAX_BATCHES = 128
MAX_RAW_BYTES = 4 * 1024 * 1024
MAX_DB_BYTES = 8 * 1024 * 1024
MAX_SEQUENCE = 2**53 - 2
GENESIS = "0" * 64
RIGHTS = ("generated_fictional", "user_declared_authorized_local_only")
CLOCKS = ("capture_only", "retrospective_declared_receipt")
MARKETS = ("crypto", "us_equity", "nepal_equity", "index_reference")
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,47}")
DISPLAY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &._:/()\-]{0,63}")
UNIT = re.compile(r"[A-Z][A-Z0-9]{1,11}")
TICKS = re.compile(r"[1-9][0-9]{0,14}")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")

TABLE = """CREATE TABLE capture_batch (
 batch_no INTEGER PRIMARY KEY CHECK(batch_no BETWEEN 1 AND 128),
 previous_head TEXT NOT NULL,
 raw_sha256 TEXT NOT NULL UNIQUE,
 head_sha256 TEXT NOT NULL UNIQUE,
 rights_scope TEXT NOT NULL,
 captured_at_utc TEXT NOT NULL,
 raw_bytes BLOB NOT NULL
) STRICT"""
UPDATE_TRIGGER = """CREATE TRIGGER capture_no_update BEFORE UPDATE ON capture_batch
BEGIN SELECT RAISE(ABORT, 'append-only archive'); END"""
DELETE_TRIGGER = """CREATE TRIGGER capture_no_delete BEFORE DELETE ON capture_batch
BEGIN SELECT RAISE(ABORT, 'append-only archive'); END"""
INSERT_TRIGGER = """CREATE TRIGGER capture_only_append BEFORE INSERT ON capture_batch
WHEN NEW.batch_no != COALESCE((SELECT MAX(batch_no) FROM capture_batch), 0) + 1
 OR NEW.previous_head != COALESCE((SELECT head_sha256 FROM capture_batch ORDER BY batch_no DESC LIMIT 1), printf('%064d', 0))
 OR EXISTS(SELECT 1 FROM capture_batch WHERE raw_sha256 = NEW.raw_sha256 OR head_sha256 = NEW.head_sha256)
BEGIN SELECT RAISE(ABORT, 'append-only archive frontier'); END"""
EXPECTED_SCHEMA = [
    ("table", "capture_batch", TABLE),
    ("trigger", "capture_no_delete", DELETE_TRIGGER),
    ("trigger", "capture_no_update", UPDATE_TRIGGER),
    ("trigger", "capture_only_append", INSERT_TRIGGER),
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def _object(pairs: list[tuple[str, object]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        require(key not in result and key not in ("__proto__", "prototype", "constructor"),
                "duplicate or forbidden JSON key")
        result[key] = value
    return result


def _bad_constant(_: str) -> None:
    raise ValueError("nonfinite JSON constant")


def exact_keys(value: object, names: set[str]) -> dict:
    require(type(value) is dict and set(value) == names, "unexpected exact object schema")
    return value


def match(value: object, pattern: re.Pattern, name: str) -> str:
    require(type(value) is str and pattern.fullmatch(value) is not None and value == value.strip(),
            f"invalid {name}")
    return value


def integer(value: object, minimum: int, maximum: int, name: str) -> int:
    # JSON 1.0 / 1e0 are exact integral numbers; do not round e.g. 1.00000000000000001.
    require(type(value) in (int, Decimal), f"invalid {name}")
    require(minimum <= value <= maximum and value == int(value), f"invalid {name}")
    return int(value)


def stamp(value: object) -> datetime:
    value = match(value, STAMP, "canonical UTC timestamp")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("invalid Gregorian UTC timestamp") from exc


def parse_tape(raw: bytes) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_TAPE_BYTES, "invalid bounded tape bytes")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_bad_constant,
                           parse_float=Decimal)
    except (UnicodeDecodeError, RecursionError, ValueError, ArithmeticError) as exc:
        raise ValueError("invalid strict JSON tape") from exc
    tape = exact_keys(value, {"schema", "session", "declaredMaxAgeSeconds", "instruments", "events"})
    require(tape["schema"] == SCHEMA, "unsupported tape schema")
    session = match(tape["session"], ID, "session")
    age = integer(tape["declaredMaxAgeSeconds"], 1, 86400, "declared age")
    require(type(tape["instruments"]) is list and 1 <= len(tape["instruments"]) <= 32,
            "expected 1–32 instruments")
    seen = set()
    instruments = []
    for item in tape["instruments"]:
        r = exact_keys(item, {"id", "market", "display", "venue", "source", "kind", "unit",
                              "decimals", "firstSequence"})
        key = match(r["id"], ID, "instrument ID")
        require(key not in seen, "duplicate instrument ID")
        seen.add(key)
        require(r["market"] in MARKETS, "unsupported market class")
        require(r["kind"] == ("index_value" if r["market"] == "index_reference" else "trade"),
                "incompatible observation kind")
        instruments.append({
            "id": key, "market": r["market"], "display": match(r["display"], DISPLAY, "display"),
            "venue": match(r["venue"], DISPLAY, "venue"), "source": match(r["source"], ID, "source"),
            "kind": r["kind"], "unit": match(r["unit"], UNIT, "price unit"),
            "decimals": integer(r["decimals"], 0, 8, "price decimals"),
            "firstSequence": integer(r["firstSequence"], 1, MAX_SEQUENCE, "initial sequence"),
        })
    require(type(tape["events"]) is list and len(tape["events"]) <= MAX_EVENTS, "too many events")
    events = []
    last = None
    for row in tape["events"]:
        r = exact_keys(row, {"instrument", "sequence", "eventUtc", "receivedUtc", "priceTicks"})
        key = match(r["instrument"], ID, "event instrument")
        require(key in seen, "event references undeclared instrument")
        event, received = stamp(r["eventUtc"]), stamp(r["receivedUtc"])
        require(event <= received, "event after receipt")
        require(last is None or received >= last, "receipt clock reverses")
        last = received
        events.append({
            "instrument": key, "sequence": integer(r["sequence"], 1, MAX_SEQUENCE, "sequence"),
            "eventUtc": r["eventUtc"], "receivedUtc": r["receivedUtc"],
            "priceTicks": match(r["priceTicks"], TICKS, "price ticks"),
        })
    return {"schema": SCHEMA, "session": session, "declaredMaxAgeSeconds": age,
            "instruments": instruments, "events": events}


def _header(tape: dict) -> dict:
    return {key: value for key, value in tape.items() if key != "events"}


def _chain_head(number: int, previous: str, raw_sha: str, rights: str, captured: str) -> str:
    return digest(canonical({
        "schema": CHAIN_SCHEMA, "batch_no": number, "previous_head": previous,
        "raw_sha256": raw_sha, "rights_scope": rights, "captured_at_utc": captured,
    }))


def _db_path(path: Path) -> Path:
    require(not path.is_symlink() and path.is_file(), "archive must be a regular existing file")
    require(path.stat().st_size <= MAX_DB_BYTES, "archive exceeds bounded file size")
    return path.resolve(strict=True)


@contextmanager
def _open(path: Path, *, writable: bool):
    resolved = _db_path(path)
    with closing(sqlite3.connect(resolved.as_uri() + ("?mode=rw" if writable else "?mode=ro"),
                                 uri=True, timeout=5.0, isolation_level=None)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        if writable:
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("BEGIN IMMEDIATE")
        else:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("BEGIN")
        try:
            require(conn.execute("PRAGMA user_version").fetchone() == (1,), "unsupported archive version")
            require(conn.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                    "unsupported archive journal mode")
            pages = conn.execute("PRAGMA page_count").fetchone()[0]
            page_size = conn.execute("PRAGMA page_size").fetchone()[0]
            require(pages * page_size <= MAX_DB_BYTES, "archive exceeds bounded page budget")
            schema = conn.execute("SELECT type,name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' "
                                  "ORDER BY type,name").fetchall()
            require(schema == EXPECTED_SCHEMA, "unexpected archive schema")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def initialize(path: Path) -> dict:
    """Create only a brand-new local database; never overwrite an existing file."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute(TABLE)
        conn.execute(UPDATE_TRIGGER)
        conn.execute(DELETE_TRIGGER)
        conn.execute(INSERT_TRIGGER)
        conn.execute("PRAGMA user_version=1")
        conn.commit()
    return {"schema": CHAIN_SCHEMA, "batch_count": 0, "head_sha256": GENESIS,
            "scope": "local append-only capture, no source authentication"}


def _require_combined_bounds(tape: dict) -> None:
    require(len(tape["events"]) <= MAX_EVENTS and len(canonical(tape)) <= MAX_TAPE_BYTES,
            "combined browser-compatible tape exceeds bounds")


def _merge(previous: dict | None, current: dict, *, check_bytes: bool = True) -> dict:
    require(bool(current["events"]), "empty batch cannot advance capture chain")
    if previous is None:
        merged = current
    else:
        require(_header(previous) == _header(current), "session/instrument/age declaration changed")
        # Under second precision, a timestamp group must be written atomically. This
        # prevents newly appended batches from adding rows at an already frozen cutoff.
        require(previous["events"][-1]["receivedUtc"] < current["events"][0]["receivedUtc"],
                "batch overlaps or reverses committed receipt frontier")
        merged = {**_header(previous), "events": previous["events"] + current["events"]}
    require(len(merged["events"]) <= MAX_EVENTS, "combined browser-compatible tape exceeds bounds")
    if check_bytes:
        _require_combined_bounds(merged)
    return merged


def _verified(conn: sqlite3.Connection, expected_head: str) -> tuple[dict | None, list[tuple], str]:
    match(expected_head, SHA, "expected archive head")
    count, total = conn.execute("SELECT COUNT(*),COALESCE(SUM(length(raw_bytes)),0) "
                                "FROM capture_batch").fetchone()
    require(count <= MAX_BATCHES and total <= MAX_RAW_BYTES, "archive exceeds batch/byte budget")
    rows = conn.execute("SELECT batch_no, previous_head, raw_sha256, head_sha256, rights_scope, "
                        "captured_at_utc, raw_bytes FROM capture_batch ORDER BY batch_no").fetchall()
    tape = None
    head = GENESIS
    last_capture = None
    rights = None
    for number, row in enumerate(rows, 1):
        seq, prev, raw_sha, actual, scope, captured, raw = row
        require(seq == number and prev == head, "broken batch chain")
        require((scope in RIGHTS or is_bound_scope(scope)) and (rights is None or scope == rights),
                "incompatible rights declaration")
        rights = scope
        capture = stamp(captured)
        require(last_capture is None or capture >= last_capture, "capture clock reverses")
        last_capture = capture
        require(type(raw) is bytes and digest(raw) == raw_sha, "stored raw bytes digest mismatch")
        head = _chain_head(seq, prev, raw_sha, scope, captured)
        require(actual == head, "stored chain digest mismatch")
        new = parse_tape(raw)
        require(bool(new["events"]) and stamp(new["events"][-1]["receivedUtc"]) <= capture,
                "declared capture predates latest receipt")
        tape = _merge(tape, new, check_bytes=False)
    # Every nonempty batch preserves the same header, and events only append. The final
    # canonical byte bound implies every earlier prefix's byte bound; avoid serializing
    # all intermediate prefixes without relaxing the count or input byte checks.
    if tape is not None:
        _require_combined_bounds(tape)
    require(head == expected_head, "expected archive head mismatch")
    return tape, rows, head


def append(path: Path, raw: bytes, *, expected_raw_sha256: str, expected_head: str,
           rights_scope: str, captured_at_utc: str, rights_record: bytes | None = None,
           expected_rights_sha256: str | None = None, rights_as_of_utc: str | None = None) -> dict:
    """Atomic compare-and-append. Exact already-stored raw bytes are idempotent
    only when metadata and the caller's current head match.
    """
    require(type(raw) is bytes and digest(raw) == match(expected_raw_sha256, SHA, "expected raw digest"),
            "independent raw digest mismatch")
    require(rights_scope in RIGHTS, "unsupported rights declaration")
    capture = stamp(captured_at_utc)
    current = parse_tape(raw)
    require(bool(current["events"]) and stamp(current["events"][-1]["receivedUtc"]) <= capture,
            "empty batch or capture before receipt")
    if rights_scope == RIGHTS[1]:
        require(type(rights_record) is bytes and type(expected_rights_sha256) is str
                and type(rights_as_of_utc) is str, "rights or capture require an independent durable rights record")
        rights_scope = bound_scope(rights_record, expected_rights_sha256, tape=current,
                                   capture_utc=captured_at_utc, as_of_utc=rights_as_of_utc)
    else:
        require(rights_record is None and expected_rights_sha256 is None and rights_as_of_utc is None,
                "generated scope cannot carry external rights metadata")
    with _open(path, writable=True) as conn:
        tape, rows, head = _verified(conn, expected_head)
        for row in rows:
            if row[2] == expected_raw_sha256:
                require(row[4:6] == (rights_scope, captured_at_utc), "duplicate bytes with conflicting metadata")
                return {"schema": CHAIN_SCHEMA, "status": "already_present", "head_sha256": head,
                        "batch_no": row[0], "raw_sha256": row[2], "previous_head": row[1],
                        "batch_count": len(rows), "event_count": len(tape["events"])}
        require(len(rows) < MAX_BATCHES and sum(len(x[6]) for x in rows) + len(raw) <= MAX_RAW_BYTES,
                "archive size limit")
        if rows:
            require(rows[-1][4] == rights_scope and stamp(rows[-1][5]) <= capture,
                    "rights or capture clock changed incompatibly")
        merged = _merge(tape, current)
        number = len(rows) + 1
        new_head = _chain_head(number, head, expected_raw_sha256, rights_scope, captured_at_utc)
        conn.execute("INSERT INTO capture_batch VALUES (?,?,?,?,?,?,?)",
                     (number, head, expected_raw_sha256, new_head, rights_scope, captured_at_utc, raw))
        # Verify exactly what the transaction intends to commit, not just the inputs.
        sealed, _, _ = _verified(conn, new_head)
        require(sealed == merged, "transaction reconstruction disagrees")
        return {"schema": CHAIN_SCHEMA, "status": "appended", "head_sha256": new_head,
                "batch_no": number, "raw_sha256": expected_raw_sha256, "previous_head": head,
                "batch_count": number, "event_count": len(merged["events"])}


def replay_state(tape: dict, cutoff_utc: str) -> list[dict]:
    """Independent Python implementation of the browser's receipt-based prefix semantics."""
    cutoff = stamp(cutoff_utc)
    result = []
    for instrument in tape["instruments"]:
        accepted = []
        known = {}
        expected = instrument["firstSequence"]
        status = "no_observation"
        eligible = duplicates = withheld = missing = 0
        for row in tape["events"]:
            if row["receivedUtc"] > cutoff_utc:
                break
            if row["instrument"] != instrument["id"]:
                continue
            eligible += 1
            if status in ("sequence_gap", "conflicting_duplicate", "out_of_order"):
                withheld += 1
                continue
            n = row["sequence"]
            if n in known:
                old = known[n]
                if old["eventUtc"] == row["eventUtc"] and old["priceTicks"] == row["priceTicks"]:
                    duplicates += 1
                    continue
                status = "conflicting_duplicate"
                withheld += 1
                continue
            if n != expected:
                status = "sequence_gap" if n > expected else "out_of_order"
                missing = max(n - expected, 0)
                withheld += 1
                continue
            if accepted and row["eventUtc"] < accepted[-1]["eventUtc"]:
                status = "out_of_order"
                withheld += 1
                continue
            accepted.append(row)
            known[n] = row
            expected += 1
            status = "within_declared_age"
        age = int((cutoff - stamp(accepted[-1]["eventUtc"])).total_seconds()) if accepted else None
        if status == "within_declared_age" and age > tape["declaredMaxAgeSeconds"]:
            status = "stale"
        result.append({"instrument": instrument, "status": status, "accepted": accepted,
                       "eligible": eligible, "duplicates": duplicates, "withheld": withheld,
                       "missingMinimum": missing, "ageSeconds": age})
    return result


def replay(path: Path, *, expected_head: str, cutoff_utc: str,
           clock: str = "capture_only", rights_record: bytes | None = None,
           expected_rights_sha256: str | None = None, rights_as_of_utc: str | None = None,
           require_export_permission: bool = False) -> tuple[dict, bytes | None]:
    """Read-only pinned verification and bounded browser-compatible local tape export.

    Default clock uses capture declaration AND row receipt. Retrospective receipt-only
    mode is explicitly unverified, not independent point-in-time data.
    """
    cutoff = stamp(cutoff_utc)
    require(clock in CLOCKS, "unsupported replay clock")
    with _open(path, writable=False) as conn:
        full, rows, head = _verified(conn, expected_head)
        scope = rows[0][4] if rows else None
        if scope == RIGHTS[1]:
            # Legacy external archives have no pinned retention evidence. Preserve
            # the bytes, but withhold replay rather than invent a rights history.
            raise ValueError("legacy unbound rights declaration; replay withheld")
        if is_bound_scope(scope):
            require(type(rights_record) is bytes and type(expected_rights_sha256) is str
                    and type(rights_as_of_utc) is str, "replay requires the original pinned rights record")
            require(full is not None and bound_scope(
                rights_record, expected_rights_sha256, tape=full, capture_utc=rows[-1][5],
                as_of_utc=rights_as_of_utc, export=require_export_permission) == scope,
                "rights record does not match committed archive scope")
        else:
            require(rights_record is None and expected_rights_sha256 is None and rights_as_of_utc is None,
                    "unexpected rights metadata for generated or empty archive")
        admitted = [r for r in rows if clock == "retrospective_declared_receipt" or stamp(r[5]) <= cutoff]
        receipt = {"schema": RECEIPT_SCHEMA, "head_sha256": head, "cutoff_utc": cutoff_utc,
                   "clock": clock, "scope": "local declared capture/receipt only; no live or authenticated evidence",
                   "batch_count": len(rows), "admitted_batches": len(admitted),
                   "rights_scope": rows[0][4] if rows else None}
        if not admitted:
            return {**receipt, "status": "no_admitted_capture", "events": 0,
                    "rows_withheld": len(full["events"]) if full else 0, "export_sha256": None,
                    "state_counts": {}}, None
        tape = None
        for row in admitted:
            tape = _merge(tape, parse_tape(row[6]), check_bytes=False)
        tape["events"] = [r for r in tape["events"] if r["receivedUtc"] <= cutoff_utc]
        out = canonical(tape)
        require(parse_tape(out) == tape, "export reconstruction disagrees")
        states = replay_state(tape, cutoff_utc)
        counts: dict[str, int] = {}
        for state in states:
            counts[state["status"]] = counts.get(state["status"], 0) + 1
        return {**receipt, "status": "local_replay_available", "events": len(tape["events"]),
                "rows_withheld": len(full["events"]) - len(tape["events"]), "export_sha256": digest(out),
                "state_counts": counts}, out
