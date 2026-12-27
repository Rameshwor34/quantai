"""Non-destructive local SDK archive privacy lifecycle review."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai import sdk_archive_lifecycle as lifecycle  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402

MAX_RECEIPT_BYTES=128*1024


def redacted(report,receipt):
    return {"scope":"local_archive_lifecycle_review_only",
            "classification":report["classification"],
            "copy_status_counts":dict(Counter(r["state"] for r in report["copy_inventory"])),
            "due_copy_count":len(report["due_copy_aliases"]),
            "retention_blockers":report["retention_blockers"],
            "consent_blockers":report["consent_blockers"],
            "export_review_status":report["export_review_status"],
            "manual_deletion_review_status":report["manual_deletion_review_status"],
            "receipt_sha256":hashlib.sha256(receipt).hexdigest(),
            "storage_encryption_verified":False,"physical_deletion_verified":False,
            "external_sharing_authorized":False,"external_sharing_performed":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--allow-private-native",action="store_true")
    p.add_argument("--write-private-receipt",type=Path)
    p.add_argument("--verify-private-receipt",type=Path)
    p.add_argument("--expected-receipt-sha256")
    a=p.parse_args()
    try:
        if ((a.verify_private_receipt is None)!=(a.expected_receipt_sha256 is None)
                or (a.verify_private_receipt is not None and a.write_private_receipt is not None)):
            raise ValueError("verification requires separate pin and no write")
        plan=native.read_local(a.plan,limit=lifecycle.MAX_PLAN_BYTES)
        report=lifecycle.review(a.archive,a.archive_sha256,plan,a.plan_sha256,
                                allow_private_native=a.allow_private_native)
        receipt=native.canonical_json(report)+b"\n"
        if len(receipt)>MAX_RECEIPT_BYTES:
            raise ValueError("private receipt exceeds bound")
        if a.verify_private_receipt is not None:
            prior=native.read_local(a.verify_private_receipt,limit=MAX_RECEIPT_BYTES)
            if hashlib.sha256(prior).hexdigest()!=a.expected_receipt_sha256 or prior!=receipt:
                raise ValueError("private receipt recomputation mismatch")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt,receipt)
        sys.stdout.buffer.write(native.canonical_json(redacted(report,receipt))+b"\n")
        return 0
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print(json.dumps({"status":"blocked","reason":"invalid exact archive or lifecycle declaration"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
