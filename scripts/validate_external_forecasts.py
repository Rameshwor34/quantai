"""Offline external binary forecast comparison and exact private receipt verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.external_forecast_validation import (  # noqa: E402
    MAX_BYTES,
    receipt_bytes,
    verify_against_source,
)
from quantai.research.external_strategy_validation import canonical_json, read_local, write_receipt  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="print descriptive aggregate-only result")
    verify = commands.add_parser("verify", help="verify independently pinned result by exact source recomputation")
    for sub in (create, verify):
        sub.add_argument("source", type=Path)
        sub.add_argument("--horizon-minutes", type=int, required=True)
        sub.add_argument("--as-of", required=True)
        sub.add_argument("--block-length", type=int, required=True)
    create.add_argument("--out", type=Path, help="optional new canonical aggregate receipt; no overwrite")
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--expected-sha256", required=True)
    args = parser.parse_args(argv)
    declarations = {"horizon_minutes": args.horizon_minutes, "as_of": args.as_of, "block_length": args.block_length}
    try:
        source = read_local(args.source, limit=MAX_BYTES)
        if args.command == "create":
            result = receipt_bytes(source, **declarations)
            if args.out is not None:
                write_receipt(args.out, result)
        else:
            receipt = read_local(args.receipt, limit=64 * 1024)
            result = canonical_json(verify_against_source(
                receipt, source, expected_sha256=args.expected_sha256, **declarations,
            )) + b"\n"
        print(result.decode("ascii"), end="")
    except (ValueError, OSError) as exc:
        error = "invalid_source_or_request" if isinstance(exc, ValueError) else "local_file_operation_failed"
        print(json.dumps({"error": error}, separators=(",", ":")), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
