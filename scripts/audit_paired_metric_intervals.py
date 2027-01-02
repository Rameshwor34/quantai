"""Audit a fixed paired net-return cohort; private scenario intervals."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import private_market_ohlcv as market  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.validate import paired_metric_intervals as intervals  # noqa: E402

MAX_RECEIPT_BYTES = 256 * 1024


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--expected-source-sha256", required=True)
    p.add_argument("--expected-plan-sha256", required=True)
    p.add_argument("--write-private-receipt", type=Path)
    p.add_argument("--verify-private-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_private_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_private_receipt is not None and a.write_private_receipt is not None)):
            raise ValueError("verification requires pin and no write")
        source = native.read_local(a.source, limit=native.MAX_BYTES)
        plan = native.read_local(a.plan, limit=intervals.MAX_PLAN_BYTES)
        report = intervals.review(source, plan, expected_source_sha256=a.expected_source_sha256,
                                  expected_plan_sha256=a.expected_plan_sha256)
        receipt = native.canonical_json(report) + b"\n"
        if len(receipt) > MAX_RECEIPT_BYTES:
            raise ValueError("receipt exceeds bound")
        if a.verify_private_receipt is not None:
            prior = native.read_local(a.verify_private_receipt, limit=MAX_RECEIPT_BYTES)
            market._pin(prior, a.expected_receipt_sha256, MAX_RECEIPT_BYTES)
            if prior != receipt:
                raise ValueError("receipt recomputation mismatch")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt, receipt)
        summary = {
            "scope": "private_fixed_cohort_resampling_scenarios_only",
            "computed_scenario_count": sum(x["status"] == "computed_scenario" for x in report["block_scenarios"]),
            "withheld_scenario_count": sum(x["status"] != "computed_scenario" for x in report["block_scenarios"]),
            "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
            "verified": a.verify_private_receipt is not None,
            "private_receipt_written": a.write_private_receipt is not None,
            "coverage_verified": False,
        }
        sys.stdout.buffer.write(native.canonical_json(summary) + b"\n")
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError, ArithmeticError):
        print(json.dumps({"status": "blocked", "reason": "invalid source, cohort, pin, arithmetic or file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
