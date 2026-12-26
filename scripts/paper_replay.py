"""Run or verify a local, explicitly opted-in synthetic paper replay."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path, append_prefix, create_journal, verify_journal  # noqa: E402
from quantai.paper.replay import load_fixture, receipt_bytes, verify_receipt  # noqa: E402


def _write_receipt(path: Path, fixture) -> dict:
    data = receipt_bytes(fixture)
    path = _checked_local_path(path, exists=False)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    sha = hashlib.sha256(data).hexdigest()
    verify_receipt(path, fixture, sha)
    return {"file_sha256": sha, "bytes": len(data)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "init", "advance", "finalize", "verify"):
        p = commands.add_parser(action)
        p.add_argument("--fixture", required=True, type=Path)
        p.add_argument("--expected-fixture-sha256", required=True)
        if action in {"run", "init"}:
            p.add_argument("--out", required=True, type=Path,
                           help="fresh local directory only; never overwrite")
        elif action in {"advance", "finalize"}:
            p.add_argument("--journal", required=True, type=Path)
            if action == "advance":
                p.add_argument("--count", required=True, type=int)
        else:
            p.add_argument("--receipt", required=True, type=Path)
            p.add_argument("--expected-receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        fixture = load_fixture(args.fixture, args.expected_fixture_sha256)
        if args.action in {"run", "init"}:
            # A new directory is explicit; do not clear partial runs.
            out = _checked_local_path(args.out, exists=False)
            out.mkdir()
            journal = out/"journal.jsonl"
            create_journal(journal, fixture)
            if args.action == "run":
                metadata = append_prefix(journal, fixture, len(fixture.events))
                if not metadata["complete"]:
                    raise ValueError("journal did not complete")
                print(_write_receipt(out/"receipt.json", fixture))
            else:
                print(verify_journal(journal, fixture))
        elif args.action == "advance":
            print(append_prefix(args.journal, fixture, args.count))
        elif args.action == "finalize":
            if not verify_journal(args.journal, fixture)["complete"]:
                raise ValueError("journal is not complete")
            print(_write_receipt(args.journal.parent/"receipt.json", fixture))
        else:
            result = verify_receipt(args.receipt, fixture, args.expected_receipt_sha256)
            print({"verified": True, "receipt_sha256": result["receipt_sha256"]})
    except (ValueError, OSError, ArithmeticError) as exc:
        print(f"paper replay rejected: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
