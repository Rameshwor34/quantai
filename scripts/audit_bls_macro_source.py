"""Run or exactly verify private BLS macro aggregate from pinned local sources."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from quantai.data.bls_macro_source import receipt_bytes  # noqa: E402
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bls-source-dir",type=Path,required=True)
    p.add_argument("--treasury-source-dir",type=Path,required=True)
    p.add_argument("--cftc-source-dir",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--verify-sha256")
    a=p.parse_args()
    try:
        result=receipt_bytes(a.bls_source_dir,a.treasury_source_dir,a.cftc_source_dir)
        pin=hashlib.sha256(result).hexdigest()
        if a.verify_sha256 is None:
            write_receipt(a.receipt,result)
        elif a.verify_sha256!=pin or read_bounded(a.receipt,2_000_000)!=result:
            raise ValueError("receipt verification failed")
        print(pin)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
