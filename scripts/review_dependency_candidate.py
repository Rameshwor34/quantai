"""Review independently pinned registry captures; no fetching or installing."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper.model import canonical  # noqa: E402
from quantai.research.dependency_candidate_review import review  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--pyproject-sha256", required=True)
    p.add_argument("--lock-sha256", required=True)
    p.add_argument("--capture", type=Path, required=True)
    p.add_argument("--capture-sha256", required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    p.add_argument("--expected-review-sha256")
    a = p.parse_args()
    try:
        result = review(a.repo, a.pyproject_sha256, a.lock_sha256, a.capture, a.capture_sha256)
        raw = canonical(result) + b"\n"
        if bool(a.verify_review) != bool(a.expected_review_sha256):
            raise ValueError("independent review pin required")
        if a.verify_review:
            if pinned_read(_checked_local_path(a.verify_review, exists=True), a.expected_review_sha256, 65536) != raw:
                raise ValueError("review differs from exact replay")
            print(json.dumps({"verified": True, "review_sha256": digest(raw)}, sort_keys=True))
        else:
            if a.write_review:
                write_receipt(_checked_local_path(a.write_review, exists=False), raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, KeyError, TypeError, ArithmeticError):
        print("Candidate review refused: check independently pinned local metadata and lock files.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
