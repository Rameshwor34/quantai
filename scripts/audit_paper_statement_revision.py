"""Review a generated account-activity statement re-export; never repair history."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_statement_revision.replay import load_inputs, receipt_bytes, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    names=("plan","revision","prior-plan","status","prior")
    for action in ("run","verify"):
        q=sub.add_parser(action)
        for name in names:
            q.add_argument(f"--{name}",type=Path,required=True)
            q.add_argument(f"--expected-{name}-sha256",required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    a=p.parse_args()
    try:
        inputs=load_inputs(*(value for n in names for value in
                             (getattr(a,n.replace("-","_")),getattr(a,"expected_"+n.replace("-","_")+"_sha256"))))
        if a.action=="run":
            raw=receipt_bytes(*inputs)
            path=_checked_local_path(a.out,exists=False)
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            pin=hashlib.sha256(raw).hexdigest()
            verify(path,pin,*inputs)
            print({"file_sha256":pin,"bytes":len(raw)})
        else:
            print({"verified":True,"receipt_sha256":verify(a.receipt,a.expected_receipt_sha256,*inputs)["receipt_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"generated statement revision rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
