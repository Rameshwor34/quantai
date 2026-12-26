"""Explicit generated incident recovery review; no actual operational action."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_incident_recovery.replay import load_inputs, receipt_bytes, verify_receipt  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        q=subs.add_parser(action)
        for kind in ("plan","transport","risk","export","signals","quotes"):
            q.add_argument(f"--{kind}",type=Path,required=True)
            q.add_argument(f"--expected-{kind}-sha256",required=True)
        q.add_argument("--expected-paper-receipt-sha256",required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        values=load_inputs(args.plan,args.expected_plan_sha256,args.transport,args.expected_transport_sha256,
                           args.risk,args.expected_risk_sha256,args.export,args.expected_export_sha256,args.signals,args.expected_signals_sha256,
                           args.quotes,args.expected_quotes_sha256,args.expected_paper_receipt_sha256)
        if args.action=="run":
            raw=receipt_bytes(*values)
            path=_checked_local_path(args.out,exists=False)
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            digest=hashlib.sha256(raw).hexdigest()
            verify_receipt(path,digest,*values)
            print({"file_sha256":digest,"bytes":len(raw)})
        else:
            checked=verify_receipt(args.receipt,args.expected_receipt_sha256,*values)
            print({"verified":True,"receipt_sha256":checked["receipt_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"local paper incident review rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
