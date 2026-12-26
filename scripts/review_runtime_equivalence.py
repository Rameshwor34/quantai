"""Compare or verify a local, policy-pinned runtime evidence review."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.research.runtime_equivalence import PATHS, persist, review_bytes  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=sorted(PATHS), required=True)
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--left-sha256", required=True)
    parser.add_argument("--right", type=Path, required=True)
    parser.add_argument("--right-sha256", required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--policy-sha256", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    parser.add_argument("--expected-review-sha256")
    args = parser.parse_args()
    try:
        raw = review_bytes(args.family, args.left, args.left_sha256, args.right, args.right_sha256,
                           args.policy, args.policy_sha256)
        if bool(args.verify_review) != bool(args.expected_review_sha256):
            raise ValueError("verification requires independent review pin")
        if args.verify_review:
            if pinned_read(_checked_local_path(args.verify_review, exists=True),
                           args.expected_review_sha256, 65536) != raw:
                raise ValueError("review replay mismatch")
            print(json.dumps({"verified": True, "review_sha256": digest(raw)}, sort_keys=True))
        else:
            if args.write_review:
                persist(args.write_review, raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Runtime review refused: check local pins, native envelope, explicit family and policy.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
