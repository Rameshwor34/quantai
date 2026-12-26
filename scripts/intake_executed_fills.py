"""Reconcile a private local executed-fill JSON export, never submit or infer a fill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research.executed_fill_intake import (  # noqa: E402
    MAX_SOURCE_BYTES,
    reconcile,
    verify_receipt,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--expected-source-sha256", required=True)
    parser.add_argument("--verify-receipt", type=Path)
    parser.add_argument("--expected-receipt-sha256")
    parser.add_argument("--write-receipt", type=Path, help="opt-in new local private aggregate receipt")
    args = parser.parse_args()
    try:
        if ((args.verify_receipt is None) != (args.expected_receipt_sha256 is None)
                or (args.verify_receipt is not None and args.write_receipt is not None)):
            raise ValueError("verification requires independent receipt pin and no write")
        blob = native.read_local(args.source, limit=MAX_SOURCE_BYTES)
        if args.verify_receipt is not None:
            observed = native.read_local(args.verify_receipt, limit=32768)
            result = verify_receipt(observed, blob, expected_source_sha256=args.expected_source_sha256,
                                    expected_receipt_sha256=args.expected_receipt_sha256)
            sys.stdout.buffer.write(native.canonical_json(result) + b"\n")
            return 0
        result = reconcile(blob, expected_source_sha256=args.expected_source_sha256)
        receipt = native.canonical_json(result) + b"\n"
        if args.write_receipt is not None:
            native.write_receipt(args.write_receipt, receipt)
        sys.stdout.buffer.write(receipt)
        return 0 if result["status"] == "matched_declared_snapshots" else 3
    except (ValueError, OSError, TypeError, KeyError):
        print(json.dumps({"status": "blocked", "reason": "invalid input, pin or local file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
