"""Explicit local generated quote-stream normalization and replay verification."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.quote_stream.replay import load_fixture, receipt_bytes, verify_receipt  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        parser=sub.add_parser(action)
        parser.add_argument("--fixture",type=Path,required=True)
        parser.add_argument("--expected-fixture-sha256",required=True)
        if action=="run":
            parser.add_argument("--out",type=Path,required=True,help="fresh local output file")
        else:
            parser.add_argument("--receipt",type=Path,required=True)
            parser.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        fixture=load_fixture(args.fixture,args.expected_fixture_sha256)
        if args.action=="run":
            raw=receipt_bytes(fixture)
            path=_checked_local_path(args.out,exists=False)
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
        print(f"quote-stream replay rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
