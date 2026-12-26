"""Verify and summarize the exact current and historical TFF captures offline."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.data.cftc_current_bridge import receipt_bytes  # noqa: E402
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-source-dir",type=Path,required=True)
    parser.add_argument("--historical-source-dir",type=Path,required=True)
    parser.add_argument("--receipt",type=Path,required=True)
    parser.add_argument("--verify-sha256")
    args=parser.parse_args()
    try:
        expected=receipt_bytes(args.current_source_dir,args.historical_source_dir)
        digest=hashlib.sha256(expected).hexdigest()
        if args.verify_sha256 is None:
            write_receipt(args.receipt,expected)
        elif digest!=args.verify_sha256 or read_bounded(args.receipt,2_000_000)!=expected:
            raise ValueError("receipt verification failed")
        print(digest)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
