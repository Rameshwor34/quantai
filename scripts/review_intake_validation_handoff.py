"""Produce or verify one independently pinned, private intake handoff receipt."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.intake_validation_handoff import persist, receipt_bytes  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write-receipt", type=Path)
    mode.add_argument("--verify-receipt", type=Path)
    parser.add_argument("--expected-receipt-sha256")
    args = parser.parse_args()
    try:
        raw = receipt_bytes(args.manifest, args.manifest_sha256)
        if bool(args.verify_receipt) != bool(args.expected_receipt_sha256):
            raise ValueError("verification requires independent pin")
        if args.verify_receipt:
            if pinned_read(args.verify_receipt, args.expected_receipt_sha256, 65536) != raw:
                raise ValueError("receipt replay mismatch")
            sys.stdout.write(json.dumps({"verified": True, "receipt_sha256": digest(raw)}, sort_keys=True) + "\n")
        else:
            if args.write_receipt:
                persist(args.write_receipt, raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, KeyError, TypeError, ArithmeticError):
        print("Handoff refused: check independent pins, family, revision and documented schema.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
