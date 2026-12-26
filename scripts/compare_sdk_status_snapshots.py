"""Compare or exactly verify two pinned local SDK status snapshots."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402
from quantai.sdk_status_snapshot_comparison import MAX_RECEIPT, persist, review_bytes  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    names = ("left-csv", "left-contract", "right-csv", "right-contract", "mapping")
    for name in names:
        p.add_argument("--"+name, type=Path, required=True)
        p.add_argument("--"+name+"-sha256", required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write-review", type=Path)
    mode.add_argument("--verify-review", type=Path)
    p.add_argument("--expected-review-sha256")
    a = p.parse_args()
    try:
        args = []
        for name in names:
            key = name.replace("-", "_")
            args.extend((getattr(a, key), getattr(a, key+"_sha256")))
        raw = review_bytes(*args)
        if bool(a.verify_review) != bool(a.expected_review_sha256):
            raise ValueError("verification requires independent review pin")
        if a.verify_review:
            if pinned_read(_checked_local_path(a.verify_review, exists=True),
                           a.expected_review_sha256, MAX_RECEIPT) != raw:
                raise ValueError("comparison replay mismatch")
            print(json.dumps({"verified": True, "review_sha256": digest(raw)}, sort_keys=True))
        else:
            if a.write_review:
                persist(a.write_review, raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Status comparison refused: check both local exchange pins, expected mapping and scope.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
