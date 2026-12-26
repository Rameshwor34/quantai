"""Explicit generated local forward-paper receipt creation and verification."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.forward_paper.replay import load_pair, receipt_bytes, verify_receipt  # noqa: E402
from quantai.paper.journal import _checked_local_path  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        q=sub.add_parser(action)
        q.add_argument("--signals",type=Path,required=True)
        q.add_argument("--expected-signals-sha256",required=True)
        q.add_argument("--quotes",type=Path,required=True)
        q.add_argument("--expected-quotes-sha256",required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True,help="fresh local output file")
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        signals,quotes=load_pair(args.signals,args.expected_signals_sha256,args.quotes,args.expected_quotes_sha256)
        if args.action=="run":
            raw=receipt_bytes(signals,quotes)
            path=_checked_local_path(args.out,exists=False)
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            pin=hashlib.sha256(raw).hexdigest()
            verify_receipt(path,signals,quotes,pin)
            print({"file_sha256":pin,"bytes":len(raw)})
        else:
            checked=verify_receipt(args.receipt,signals,quotes,args.expected_receipt_sha256)
            print({"verified":True,"receipt_sha256":checked["receipt_sha256"]})
    except (OSError,ValueError,ArithmeticError) as exc:
        print(f"generated forward paper replay rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
