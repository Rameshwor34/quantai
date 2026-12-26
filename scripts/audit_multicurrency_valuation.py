"""Explicit local generated multi-currency valuation replay and verification."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.multicurrency.replay import checked_path, load_fixture, receipt_bytes, verify_receipt  # noqa: E402


def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        parser=sub.add_parser(action)
        parser.add_argument("--fixture",type=Path,required=True)
        parser.add_argument("--expected-fixture-sha256",required=True)
        if action == "run":
            parser.add_argument("--out",type=Path,required=True,help="fresh local file; never overwrite")
        else:
            parser.add_argument("--receipt",type=Path,required=True)
            parser.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        fixture=load_fixture(args.fixture,args.expected_fixture_sha256)
        if args.action == "run":
            raw=receipt_bytes(fixture)
            path=checked_path(args.out,existing_file=False)
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            pin=hashlib.sha256(raw).hexdigest()
            verify_receipt(path,fixture,pin)
            print({"file_sha256":pin,"bytes":len(raw)})
        else:
            result=verify_receipt(args.receipt,fixture,args.expected_receipt_sha256)
            print({"verified":True,"receipt_sha256":result["receipt_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"valuation replay rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
