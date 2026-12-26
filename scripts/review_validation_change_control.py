"""Compare two independently pinned local validation revisions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.validation_change_control import digest, persist, pinned_read, receipt_bytes  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", required=True, type=Path)
    parser.add_argument("--prior-sha256", required=True)
    parser.add_argument("--current", required=True, type=Path)
    parser.add_argument("--current-sha256", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write-receipt", type=Path)
    mode.add_argument("--verify-receipt", type=Path)
    parser.add_argument("--expected-receipt-sha256")
    a = parser.parse_args()
    try:
        raw = receipt_bytes(a.prior, a.prior_sha256, a.current, a.current_sha256)
        if bool(a.verify_receipt) != bool(a.expected_receipt_sha256):
            raise ValueError("verification requires independent pin")
        if a.verify_receipt:
            if pinned_read(a.verify_receipt, a.expected_receipt_sha256, 65536) != raw:
                raise ValueError("receipt replay mismatch")
            sys.stdout.write(json.dumps({"verified": True, "receipt_sha256": digest(raw)}, sort_keys=True) + "\n")
        else:
            if a.write_receipt:
                persist(a.write_receipt, raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, KeyError, TypeError):
        print("Validation change-control refused: check pins, revision linkage and exact schema.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
