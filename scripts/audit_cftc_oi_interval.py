"""Offline CFTC OI fixed retrospective interval evidence."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.cftc_oi_interval import receipt_bytes  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical-source-dir",required=True,type=Path)
    p.add_argument("--cftc-source-dir",required=True,type=Path)
    p.add_argument("--receipt",required=True,type=Path)
    p.add_argument("--verify-sha256")
    a=p.parse_args()
    try:
        raw=receipt_bytes(a.historical_source_dir,a.cftc_source_dir)
        digest=hashlib.sha256(raw).hexdigest()
        if a.verify_sha256 is None:
            write_receipt(a.receipt,raw)
        elif digest!=a.verify_sha256 or read_bounded(a.receipt,2_000_000)!=raw:
            raise ValueError("receipt mismatch")
        print(digest)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
