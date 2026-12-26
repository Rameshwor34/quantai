"""Local generated provider-like paper account activity comparison; no broker or HTTP."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_activity_readonly.replay import load_inputs, receipt_bytes, verify_receipt  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        q=subs.add_parser(action)
        for name in ("fixture","status","neutral","signals","quotes"):
            q.add_argument(f"--{name}",type=Path,required=True)
            q.add_argument(f"--expected-{name}-sha256",required=True)
        q.add_argument("--expected-paper-receipt-sha256",required=True)
        q.add_argument("--expected-neutral-receipt-sha256",required=True)
        q.add_argument("--expected-status-receipt-sha256",required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        values=load_inputs(args.fixture,args.expected_fixture_sha256,args.status,args.expected_status_sha256,args.neutral,args.expected_neutral_sha256,
                           args.signals,args.expected_signals_sha256,args.quotes,args.expected_quotes_sha256,
                           args.expected_paper_receipt_sha256,args.expected_neutral_receipt_sha256,args.expected_status_receipt_sha256)
        if args.action=="run":
            raw=receipt_bytes(*values)
            path=_checked_local_path(args.out,exists=False)
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            pin=hashlib.sha256(raw).hexdigest()
            verify_receipt(path,pin,*values)
            print({"file_sha256":pin,"bytes":len(raw)})
        else:
            checked=verify_receipt(args.receipt,args.expected_receipt_sha256,*values)
            print({"verified":True,"receipt_sha256":checked["receipt_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"generated account activity import rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
