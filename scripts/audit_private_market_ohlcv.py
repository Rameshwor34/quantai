"""Audit local authorized neutral OHLCV source and declared support clocks."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.private_market_ohlcv import (  # noqa: E402
    CLOCKS,
    MAX_CSV_BYTES,
    MAX_METADATA_BYTES,
    receipt_bytes,
    verify_receipt,
)
from quantai.research import external_strategy_validation as native  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--expected-csv-sha256", required=True)
    parser.add_argument("--expected-metadata-sha256", required=True)
    parser.add_argument("--as-of-utc", required=True)
    parser.add_argument("--clock", required=True, choices=CLOCKS)
    parser.add_argument("--write-receipt", type=Path)
    parser.add_argument("--verify-receipt", type=Path)
    parser.add_argument("--expected-receipt-sha256")
    args = parser.parse_args()
    try:
        if ((args.verify_receipt is None) != (args.expected_receipt_sha256 is None)
                or (args.verify_receipt is not None and args.write_receipt is not None)):
            raise ValueError("verification requires separate pin and no write")
        source = native.read_local(args.csv, limit=MAX_CSV_BYTES)
        metadata = native.read_local(args.metadata, limit=MAX_METADATA_BYTES)
        kwargs = {"expected_csv_sha256": args.expected_csv_sha256,
                  "expected_metadata_sha256": args.expected_metadata_sha256,
                  "as_of_utc": args.as_of_utc, "clock": args.clock}
        if args.verify_receipt is not None:
            observed = native.read_local(args.verify_receipt, limit=32768)
            result = verify_receipt(observed, source, metadata, expected_receipt_sha256=args.expected_receipt_sha256,
                                    **kwargs)
            sys.stdout.buffer.write(native.canonical_json(result) + b"\n")
            return 0
        receipt = receipt_bytes(source, metadata, **kwargs)
        if args.write_receipt is not None:
            native.write_receipt(args.write_receipt, receipt)
        sys.stdout.buffer.write(receipt)
        return 0
    except (TypeError, ValueError, OSError, KeyError, OverflowError):
        print(json.dumps({"status": "blocked", "reason": "invalid source, metadata, clock, pin or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
