"""Local private portfolio snapshot from explicit decimal amounts, holdings, marks and FX."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.multicurrency.intake import MAX_BYTES, receipt_bytes, verify_against_source  # noqa: E402
from quantai.multicurrency.model import canonical  # noqa: E402
from quantai.multicurrency.replay import MAX_RECEIPT_BYTES, checked_path, read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="print private aggregate snapshot; optional new local receipt")
    verify = commands.add_parser("verify", help="exact source recomputation against independently pinned receipt")
    for sub in (create, verify):
        sub.add_argument("source", type=Path)
    create.add_argument("--out", type=Path, help="new local aggregate receipt; never overwrite")
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--expected-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        source = read_bounded(args.source, MAX_BYTES)
        if args.command == "create":
            result = receipt_bytes(source)
            if args.out is not None:
                write_receipt(checked_path(args.out, existing_file=False), result)
        else:
            raw = read_bounded(args.receipt, MAX_RECEIPT_BYTES)
            result = canonical(verify_against_source(raw, source, expected_sha256=args.expected_sha256)) + b"\n"
        print(result.decode("ascii"), end="")
    except (ValueError, OSError, ArithmeticError) as exc:
        error = "local_file_operation_failed" if isinstance(exc, OSError) else "portfolio_intake_rejected"
        print(json.dumps({"error": error}, separators=(",", ":")), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
