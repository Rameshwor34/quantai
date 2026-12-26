"""Generated paired pending-position mark bracket arithmetic; no actual risk guarantee."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_pending_mark_brackets.replay import load_inputs, receipt_bytes, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="action",required=True)
    names=("fixture","valuation-source","funding-source","settlement-source","fee-source","action-source")
    for action in ("run","verify"):
        q=subs.add_parser(action)
        for name in names:
            q.add_argument("--"+name,type=Path,required=True)
            q.add_argument("--expected-"+name+"-sha256",required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    a=p.parse_args()
    try:
        inputs=load_inputs(*(v for n in names for v in
                             (getattr(a,n.replace("-","_")),getattr(a,"expected_"+n.replace("-","_")+"_sha256"))))
        if a.action=="run":
            raw=receipt_bytes(*inputs)
            path=_checked_local_path(a.out,exists=False)
            with path.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            pin=hashlib.sha256(raw).hexdigest()
            verify(path,pin,*inputs)
            print({"file_sha256":pin,"bytes":len(raw)})
        else:
            print({"verified":True,"receipt_sha256":verify(a.receipt,a.expected_receipt_sha256,*inputs)["receipt_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"generated bracket review rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
