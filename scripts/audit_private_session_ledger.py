"""Audit neutral private OHLCV against explicit caller-declared session ledger."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import private_market_ohlcv as market  # noqa: E402
from quantai.data import private_session_ledger as session  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--expected-source-sha256", required=True)
    p.add_argument("--expected-ledger-sha256", required=True)
    p.add_argument("--clock", choices=session.CLOCKS, required=True)
    p.add_argument("--as-of-utc", required=True)
    p.add_argument("--write-receipt", type=Path)
    p.add_argument("--verify-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_receipt is not None and a.write_receipt is not None)):
            raise ValueError("verification requires pin and no write")
        source = native.read_local(a.source, limit=market.MAX_CSV_BYTES)
        ledger = native.read_local(a.ledger, limit=session.MAX_LEDGER_BYTES)
        kwargs = dict(expected_source_sha256=a.expected_source_sha256,
                      expected_ledger_sha256=a.expected_ledger_sha256, clock=a.clock, as_of_utc=a.as_of_utc)
        if a.verify_receipt is not None:
            result = session.verify_receipt(native.read_local(a.verify_receipt, limit=65536), source, ledger,
                                            expected_receipt_sha256=a.expected_receipt_sha256, **kwargs)
            receipt = native.canonical_json(result) + b"\n"
        else:
            receipt = session.receipt_bytes(source, ledger, **kwargs)
            if a.write_receipt is not None:
                native.write_receipt(a.write_receipt, receipt)
        sys.stdout.buffer.write(receipt)
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError):
        print(json.dumps({"status": "blocked", "reason": "invalid source, ledger, clock, pin or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
