"""Render or verify blocked-source synthetic oil reference witness offline."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.oil_reference_witness import receipt_bytes  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blocked-eia-receipt",type=Path,required=True)
    p.add_argument("--blocked-fred-receipt",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--verify-sha256")
    a=p.parse_args()
    try:
        result=receipt_bytes(a.blocked_eia_receipt,a.blocked_fred_receipt)
        digest=hashlib.sha256(result).hexdigest()
        if a.verify_sha256 is None:
            write_receipt(a.receipt,result)
        elif a.verify_sha256!=digest or read_bounded(a.receipt,2_000_000)!=result:
            raise ValueError("receipt verification failed")
        print(digest)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
