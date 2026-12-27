"""Local-only point-in-time identity, eligibility and indicative lot sizing."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.data.security_master import CAP, evaluate  # noqa: E402
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--expected-input-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.input, CAP)
        if hashlib.sha256(raw).hexdigest() != args.expected_input_sha256:
            raise ValueError("input SHA-256 mismatch")
        report = evaluate(raw)
        body = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        write_receipt(args.out, body)
        print(hashlib.sha256(body).hexdigest())
        return 0
    except (ValueError, OSError, ArithmeticError) as exc:
        print(f"withheld: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
