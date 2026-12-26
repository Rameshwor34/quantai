"""Observe or compare reviewed corrected-package stdlib-only portability."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.research.stdlib_source_portability import MAX_RECEIPT, compare_paths, observe, persist  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    a = sub.add_parser("observe")
    a.add_argument("--archive", type=Path, required=True)
    a.add_argument("--revision", required=True)
    a.add_argument("--archive-sha256", required=True)
    a.add_argument("--inventory-sha256", required=True)
    a.add_argument("--workdir", type=Path, required=True)
    a.add_argument("--execute-reviewed-generated", action="store_true")
    a.add_argument("--write-observation", type=Path)
    b = sub.add_parser("compare")
    for side in ("left","right"):
        b.add_argument("--"+side, type=Path, required=True)
        b.add_argument("--"+side+"-sha256", required=True)
    mode=b.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    b.add_argument("--review-sha256")
    args=parser.parse_args()
    try:
        if args.action == "observe":
            if args.write_observation:
                path=_checked_local_path(args.write_observation,exists=False)
                if path.exists() or path.is_symlink():
                    raise FileExistsError("observation output already exists")
            raw=observe(args.archive,args.revision,args.archive_sha256,args.inventory_sha256,
                        args.workdir,execute=args.execute_reviewed_generated)
            if args.write_observation:
                persist(args.write_observation,raw)
            sys.stdout.buffer.write(raw)
        else:
            raw=compare_paths(args.left,args.left_sha256,args.right,args.right_sha256)
            if bool(args.verify_review)!=bool(args.review_sha256):
                raise ValueError("independently pinned review required")
            if args.verify_review:
                if pinned_read(args.verify_review,args.review_sha256,MAX_RECEIPT)!=raw:
                    raise ValueError("comparison replay differs")
                print(json.dumps({"verified":True,"review_sha256":digest(raw)},sort_keys=True))
            else:
                if args.write_review:
                    persist(args.write_review,raw)
                sys.stdout.buffer.write(raw)
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError):
        print("Reviewed package smoke refused: check exact archive, runtime, fresh output and observation pins.",
              file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
