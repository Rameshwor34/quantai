"""Private retrospective reference-era stability review of existing exact captures."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research.reference_era_stability import audit  # noqa: E402

MAX_RECEIPT_BYTES = 128 * 1024


def redacted(report: dict, receipt: bytes) -> dict:
    return {
        "scope": "retrospective_reference_support_only",
        "design_sha256": report["design_sha256"],
        "body_sha256": report["receipt_sha256"],
        "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
        "eras": [{k: row[k] for k in ("era", "candidate_issues", "complete_issues", "withheld_missing",
                                      "expanding_prior_complete", "previous_era_complete", "fit_status")}
                 for row in report["era_results"]],
        "as_issued_verified": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--h10-source-dir", type=Path)
    p.add_argument("--write-private-receipt", type=Path)
    p.add_argument("--verify-private-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_private_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_private_receipt is not None and a.write_private_receipt is not None)):
            raise ValueError("verification requires pin and no write")
        report = audit(a.source_dir, a.h10_source_dir)
        receipt = native.canonical_json(report)+b"\n"
        if len(receipt) > MAX_RECEIPT_BYTES:
            raise ValueError("private receipt exceeds bound")
        if a.verify_private_receipt is not None:
            previous = native.read_local(a.verify_private_receipt, limit=MAX_RECEIPT_BYTES)
            if hashlib.sha256(previous).hexdigest() != a.expected_receipt_sha256 or previous != receipt:
                raise ValueError("private receipt recomputation mismatch")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt, receipt)
        sys.stdout.buffer.write(native.canonical_json(redacted(report, receipt))+b"\n")
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print(json.dumps({"status": "blocked", "reason": "invalid native pinned capture or private receipt"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
