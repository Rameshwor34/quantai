"""Create, compare-and-append and replay a private bounded market capture archive."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.market_capture_recovery import (  # noqa: E402
    MAX_BACKUP_BYTES,
    backup_generated,
    restore_generated,
)
from quantai.data.market_capture_store import (  # noqa: E402
    CLOCKS,
    MAX_TAPE_BYTES,
    RIGHTS,
    append,
    initialize,
    replay,
)
from quantai.data.market_source_rights import MAX_RECORD_BYTES, review_rights  # noqa: E402


def read_capture(path: Path, max_bytes: int = MAX_TAPE_BYTES) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("source must be a regular non-symlink file")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("source must be a regular file")
        data = f.read(max_bytes + 1)
    if not 0 < len(data) <= max_bytes:
        raise ValueError("source exceeds bounded size")
    return data


def export_once(path: Path, payload: bytes) -> None:
    """Publish a fully written private file without overwriting an existing path."""
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".quantai-capture-", delete=False) as f:
        temporary = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.link(temporary, path)  # exact creation, never replaces or follows an existing target
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create a new private database")
    init.add_argument("--db", type=Path, required=True)
    add = commands.add_parser("append", help="append a pinned source batch, no existing rows changed")
    add.add_argument("--db", type=Path, required=True)
    add.add_argument("--source", type=Path, required=True)
    add.add_argument("--expected-raw-sha256", required=True)
    add.add_argument("--expected-head", required=True)
    add.add_argument("--rights-scope", choices=RIGHTS, required=True)
    add.add_argument("--captured-at-utc", required=True)
    check = commands.add_parser("replay", help="verify against the expected head and review an as-of local prefix")
    check.add_argument("--db", type=Path, required=True)
    check.add_argument("--expected-head", required=True)
    check.add_argument("--cutoff-utc", required=True)
    check.add_argument("--clock", choices=CLOCKS, default="capture_only")
    check.add_argument("--export-private-tape", type=Path,
                       help="explicitly write exact declared observations to a new local browser-compatible JSON file")
    for command in (add, check):
        command.add_argument("--rights-record", type=Path, help="exact local rights metadata; mandatory for external durable capture")
        command.add_argument("--expected-rights-sha256", help="independently retained rights metadata SHA-256")
        command.add_argument("--rights-as-of-utc", help="separate declared authority review UTC, not the replay cutoff")
    rights = commands.add_parser("review-rights", help="review metadata only; connect no feed or store")
    rights.add_argument("--rights-record", type=Path, required=True)
    rights.add_argument("--expected-rights-sha256", required=True)
    rights.add_argument("--rights-as-of-utc", required=True)
    backup = commands.add_parser("backup-generated", help="backup only a declared fictional archive")
    backup.add_argument("--db", type=Path, required=True)
    backup.add_argument("--expected-head", required=True)
    backup.add_argument("--out", type=Path, required=True)
    restore = commands.add_parser("restore-generated", help="restore a separately pinned fictional backup to a new DB")
    restore.add_argument("--db", type=Path, required=True)
    restore.add_argument("--source", type=Path, required=True)
    restore.add_argument("--expected-head", required=True)
    restore.add_argument("--expected-backup-sha256", required=True)
    args = parser.parse_args()
    try:
        metadata = {}
        if args.command in ("append", "replay", "review-rights"):
            metadata = {
                "rights_record": read_capture(args.rights_record, MAX_RECORD_BYTES) if args.rights_record else None,
                "expected_rights_sha256": args.expected_rights_sha256,
                "rights_as_of_utc": args.rights_as_of_utc,
            }
        if args.command == "review-rights":
            receipt = review_rights(metadata["rights_record"], metadata["expected_rights_sha256"],
                                     as_of_utc=metadata["rights_as_of_utc"])
            print(json.dumps(receipt, sort_keys=True))
            return 2 if receipt["route"] == "blocked" else 0
        if args.command == "backup-generated":
            receipt, payload = backup_generated(args.db, expected_head=args.expected_head)
            export_once(args.out, payload)
        elif args.command == "restore-generated":
            receipt = restore_generated(args.db, read_capture(args.source, MAX_BACKUP_BYTES),
                                        expected_head=args.expected_head,
                                        expected_backup_sha256=args.expected_backup_sha256)
        elif args.command == "init":
            receipt = initialize(args.db)
        elif args.command == "append":
            receipt = append(args.db, read_capture(args.source), expected_raw_sha256=args.expected_raw_sha256,
                             expected_head=args.expected_head, rights_scope=args.rights_scope,
                             captured_at_utc=args.captured_at_utc, **metadata)
        else:
            receipt, data = replay(args.db, expected_head=args.expected_head, cutoff_utc=args.cutoff_utc,
                                   clock=args.clock, require_export_permission=args.export_private_tape is not None,
                                   **metadata)
            if args.export_private_tape is not None:
                if data is None:
                    raise ValueError("no admitted capture to export")
                export_once(args.export_private_tape, data)
            receipt["private_export_written"] = args.export_private_tape is not None
        print(json.dumps(receipt, sort_keys=True))
        return 0
    except (TypeError, ValueError, OSError, sqlite3.Error, ArithmeticError):
        # Do not expose source bytes, input paths, instrument names or SQL errors.
        print(json.dumps({"status": "blocked", "reason": "invalid source, rights, clock, pin, archive or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
