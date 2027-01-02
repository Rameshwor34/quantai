"""Private research-only, capture-pinned share-volume horizon audit."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import private_market_ohlcv as market  # noqa: E402
from quantai.data import private_session_ledger as session  # noqa: E402
from quantai.portfolio import shared_volume_horizon as volume  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402

MAX_RECEIPT_BYTES = 512 * 1024


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    for role in ("source", "ledger", "plan"):
        p.add_argument(f"--{role}", type=Path, required=True)
        p.add_argument(f"--expected-{role}-sha256", required=True)
    p.add_argument("--write-private-receipt", type=Path)
    p.add_argument("--verify-private-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_private_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_private_receipt is not None and a.write_private_receipt is not None)):
            raise ValueError("verification requires pin and no write")
        source = native.read_local(a.source, limit=market.MAX_CSV_BYTES)
        ledger = native.read_local(a.ledger, limit=session.MAX_LEDGER_BYTES)
        plan = native.read_local(a.plan, limit=volume.MAX_PLAN_BYTES)
        result = volume.review(source, ledger, plan, expected_source_sha256=a.expected_source_sha256,
                               expected_ledger_sha256=a.expected_ledger_sha256,
                               expected_plan_sha256=a.expected_plan_sha256)
        receipt = native.canonical_json(result) + b"\n"
        if len(receipt) > MAX_RECEIPT_BYTES:
            raise ValueError("excess receipt size")
        if a.verify_private_receipt is not None:
            previous = native.read_local(a.verify_private_receipt, limit=MAX_RECEIPT_BYTES)
            market._pin(previous, a.expected_receipt_sha256, MAX_RECEIPT_BYTES)
            if previous != receipt:
                raise ValueError("receipt recomputation mismatch")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt, receipt)
        # Default output contains no instrument, shares, clock dates or capacity.
        # Counts and hashes can still reveal private scope: share deliberately.
        summary = {
            "scope": "local_conditional_volume_proxy_only",
            "instrument_groups": len(result["instruments"]),
            "supported_groups": sum(row["status"] == "conditional_volume_proxy_only"
                                    for row in result["instruments"]),
            "withheld_groups": sum(row["status"] == "withheld" for row in result["instruments"]),
            "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
            "verified": a.verify_private_receipt is not None,
            "private_receipt_written": a.write_private_receipt is not None,
            "actual_execution_supported": False,
        }
        sys.stdout.buffer.write(native.canonical_json(summary) + b"\n")
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError):
        print(json.dumps({"status": "blocked", "reason": "invalid source, ledger, plan, pin or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
