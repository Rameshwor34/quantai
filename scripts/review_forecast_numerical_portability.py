"""Capture or compare fixed generated binary64 forecast portability observations."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research.forecast_numerical_portability import MAX_BYTES, capture, compare_paths, persist  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    a = sub.add_parser("capture")
    a.add_argument("--fixture", type=Path, required=True)
    a.add_argument("--write-observation", type=Path)
    b = sub.add_parser("compare")
    for side in ("left", "right"):
        b.add_argument("--"+side, type=Path, required=True)
        b.add_argument("--"+side+"-sha256", required=True)
    mode = b.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    b.add_argument("--review-sha256")
    args = p.parse_args()
    try:
        if args.action == "capture":
            raw = capture(args.fixture)
            if args.write_observation:
                persist(args.write_observation, raw)
            sys.stdout.buffer.write(raw)
            return 0 if json.loads(raw)["status"] == "exact_numerical_contract_passed" else 3
        raw = compare_paths(args.left, args.left_sha256, args.right, args.right_sha256)
        if bool(args.verify_review) != bool(args.review_sha256):
            raise ValueError("independently pinned review required")
        if args.verify_review:
            if pinned_read(args.verify_review, args.review_sha256, MAX_BYTES) != raw:
                raise ValueError("review replay differs")
            print(json.dumps({"verified": True, "review_sha256": digest(raw)}, sort_keys=True))
        else:
            if args.write_review:
                persist(args.write_review, raw)
            sys.stdout.buffer.write(raw)
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError, RecursionError):
        print("Numerical portability review refused: check frozen source/fixture, runtime and exact observation pins.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
