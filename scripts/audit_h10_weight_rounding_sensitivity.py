"""Compute fixed hypothetical H.10 log-index sensitivities from local rounded weights."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research import h10_weight_rounding_sensitivity as review  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--transcription", type=Path, required=True)
    p.add_argument("--expected-sha256", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--local-research-rights-declared", action="store_true")
    g.add_argument("--generated-test-only", action="store_true")
    p.add_argument("--write-private-receipt", type=Path)
    a = p.parse_args()
    try:
        blob = native.read_local(a.transcription, limit=review.MAX_BYTES)
        r = review.audit(blob, a.expected_sha256, generated=a.generated_test_only)
        receipt = native.canonical_json(r)+b"\n"
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt, receipt)
        sys.stdout.buffer.write(native.canonical_json(review.redacted(r, receipt))+b"\n")
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print(json.dumps({"status": "blocked", "reason": "invalid local rounded-weight transcription or receipt"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
