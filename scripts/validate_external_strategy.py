"""Create or reverify a private descriptive external-strategy return receipt."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.external_strategy_validation import (  # noqa: E402
    canonical_json,
    read_local,
    receipt_bytes,
    verify_against_source,
    write_receipt,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="read paired CSV; print aggregate-only result")
    verify = commands.add_parser("verify", help="recompute exact receipt against original local source and pin")
    for sub in (create, verify):
        sub.add_argument("source", type=Path)
        sub.add_argument("--basis", choices=["gross", "net"], required=True)
        sub.add_argument("--clock", choices=["business_daily", "calendar_daily"], required=True)
    create.add_argument("--out", type=Path, help="optional new receipt file; never overwrite")
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--expected-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        source = read_local(args.source)
        if args.command == "create":
            result = receipt_bytes(source, basis=args.basis, clock=args.clock)
            if args.out is not None:
                write_receipt(args.out, result)
        else:
            receipt = read_local(args.receipt, limit=64 * 1024)
            result = canonical_json(verify_against_source(
                receipt, source, expected_sha256=args.expected_sha256, basis=args.basis, clock=args.clock,
            )) + b"\n"
        print(result.decode("ascii"), end="")
    except (ValueError, OSError) as exc:
        # Never emit path, source row, raw content, or a filesystem-generated detail.
        code = "invalid_source_or_request" if isinstance(exc, ValueError) else "local_file_operation_failed"
        print(json.dumps({"error": code}, separators=(",", ":")), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
