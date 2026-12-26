"""Review exact committed source-diff impact, not a reduced release authorization."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.release_diff_impact import persist, review, verify  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=ROOT)
    p.add_argument("--base", required=True)
    p.add_argument("--candidate", required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    p.add_argument("--review-sha256")
    args = p.parse_args()
    try:
        if bool(args.verify_review) != bool(args.review_sha256):
            raise ValueError("independent exact review pin required")
        if args.verify_review:
            print(json.dumps(verify(args.repo,args.base,args.candidate,args.verify_review,args.review_sha256),
                             sort_keys=True))
        else:
            raw = review(args.repo,args.base,args.candidate)
            if args.write_review:
                persist(args.write_review,raw)
            sys.stdout.buffer.write(raw)
    except (ValueError,OSError,TypeError,OverflowError,RecursionError,UnicodeError,subprocess.SubprocessError):
        print("Committed impact review refused: verify exact local revisions, forward ancestry and public tree bounds. Full release validation remains required.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
