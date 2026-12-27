"""Private pinned B39 reference-model interpretation only."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research.reference_model_interpretation import audit  # noqa: E402

MAX_RECEIPT_BYTES = 256*1024


def redacted(report, receipt):
    return {
        "scope":"private_reference_interpretation_support_only",
        "design_sha256":report["design_sha256"],"body_sha256":report["receipt_sha256"],
        "receipt_sha256":hashlib.sha256(receipt).hexdigest(),
        "eras":[{
            "era":r["era"],"held_issues":r["held_issues"],"status":r["status"],
            "common_supported_issues":r["common_supported_issues"],
            "arms":None if r["arms"] is None else {
                key:{"groups":{g:{"status_counts":item["status_counts"],
                                  "supported_issues":item["supported_issues"]}
                               for g,item in arm["groups"].items()}}
                for key,arm in r["arms"].items()
            },
        } for r in report["era_results"]],
        "as_issued_verified":False,"causal_claim":False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir",type=Path,required=True)
    p.add_argument("--h10-source-dir",type=Path)
    p.add_argument("--write-private-receipt",type=Path)
    p.add_argument("--verify-private-receipt",type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        if ((a.verify_private_receipt is None)!=(a.expected_receipt_sha256 is None)
                or (a.verify_private_receipt is not None and a.write_private_receipt is not None)):
            raise ValueError("verification requires independent pin and no write")
        report = audit(a.source_dir,a.h10_source_dir)
        receipt = native.canonical_json(report)+b"\n"
        if len(receipt)>MAX_RECEIPT_BYTES:
            raise ValueError("private receipt exceeds size bound")
        if a.verify_private_receipt is not None:
            prior = native.read_local(a.verify_private_receipt,limit=MAX_RECEIPT_BYTES)
            if hashlib.sha256(prior).hexdigest()!=a.expected_receipt_sha256 or prior!=receipt:
                raise ValueError("private receipt recomputation mismatch")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt,receipt)
        sys.stdout.buffer.write(native.canonical_json(redacted(report,receipt))+b"\n")
        return 0
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print(json.dumps({"status":"blocked","reason":"invalid pinned reference sources or private receipt"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
