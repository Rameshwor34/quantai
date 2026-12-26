"""Review or exactly replay an independently pinned SDK job resource budget."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402
from quantai.sdk_resource_budget import MAX_RECEIPT, compose_paths, persist  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "budget"):
        parser.add_argument("--"+name, type=Path, required=True)
        parser.add_argument("--"+name+"-sha256", required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--write-review", type=Path)
    modes.add_argument("--verify-review", type=Path)
    parser.add_argument("--review-sha256")
    args = parser.parse_args()
    try:
        result = compose_paths(args.manifest, args.manifest_sha256, args.budget, args.budget_sha256)
        if bool(args.verify_review) != bool(args.review_sha256):
            raise ValueError("independent review pin required")
        if args.verify_review:
            if pinned_read(args.verify_review, args.review_sha256, MAX_RECEIPT) != result:
                raise ValueError("exact review replay mismatch")
            print(json.dumps({"verified": True, "review_sha256": digest(result)}, sort_keys=True))
        else:
            if args.write_review:
                persist(args.write_review, result)
            sys.stdout.buffer.write(result)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        print("Resource review refused: check exact pins, policy, local source and output paths.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
