"""Review or replay two independently pinned generated-only OpenAPI snapshots."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.generated_api_schema_compatibility import MAX_RECEIPT, persist, review_paths  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate"):
        parser.add_argument("--"+name, type=Path, required=True)
        parser.add_argument("--"+name+"-sha256", required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write-review", type=Path)
    group.add_argument("--verify-review", type=Path)
    parser.add_argument("--review-sha256")
    args = parser.parse_args()
    try:
        raw = review_paths(args.baseline, args.baseline_sha256, args.candidate, args.candidate_sha256)
        if bool(args.verify_review) != bool(args.review_sha256):
            raise ValueError("verification requires independent review pin")
        if args.verify_review:
            if pinned_read(args.verify_review, args.review_sha256, MAX_RECEIPT) != raw:
                raise ValueError("review replay mismatch")
            print(json.dumps({"verified": True, "review_sha256": digest(raw)}, sort_keys=True))
        else:
            if args.write_review:
                persist(args.write_review, raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError):
        print("Schema review refused: check local pins, baseline policy and output path.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
