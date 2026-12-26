"""Offline context-support audit of authorized OHLCV and exact pinned CFTC archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import private_cftc_bridge as b  # noqa: E402
from quantai.data import private_market_ohlcv as m  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("csv", "metadata", "mapping", "source-dir"):
        p.add_argument("--"+name, type=Path, required=True)
    for name in ("csv", "metadata", "mapping"):
        p.add_argument("--expected-"+name+"-sha256", required=True)
    p.add_argument("--as-of-utc", required=True)
    p.add_argument("--clock", choices=m.CLOCKS, required=True)
    p.add_argument("--lag-days", type=int, choices=b.LAGS, required=True)
    p.add_argument("--write-receipt", type=Path)
    p.add_argument("--verify-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_receipt is not None and a.write_receipt is not None)):
            raise ValueError("verification requires receipt pin and no write")
        result = b.bridge(native.read_local(a.csv, limit=m.MAX_CSV_BYTES),
                          native.read_local(a.metadata, limit=m.MAX_METADATA_BYTES),
                          native.read_local(a.mapping, limit=b.MAX_MAPPING_BYTES),
                          expected_csv_sha256=a.expected_csv_sha256, expected_metadata_sha256=a.expected_metadata_sha256,
                          expected_mapping_sha256=a.expected_mapping_sha256, as_of_utc=a.as_of_utc,
                          clock=a.clock, lag_days=a.lag_days, source_dir=a.source_dir)
        receipt = native.canonical_json(result) + b"\n"
        if a.verify_receipt is not None:
            observed = native.read_local(a.verify_receipt, limit=32768)
            if hashlib.sha256(observed).hexdigest() != a.expected_receipt_sha256 or observed != receipt:
                raise ValueError("receipt pin or recomputation mismatch")
            receipt = native.canonical_json({"verified": True, "receipt_sha256": a.expected_receipt_sha256,
                                             "scope": "byte_identity_and_descriptive_recomputation"}) + b"\n"
        elif a.write_receipt is not None:
            native.write_receipt(a.write_receipt, receipt)
        sys.stdout.buffer.write(receipt)
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError):
        print(json.dumps({"status": "blocked", "reason": "invalid input, mapping, clock, source pin or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
