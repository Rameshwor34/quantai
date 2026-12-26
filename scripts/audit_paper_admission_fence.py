"""Generated local registry fencing and historical evidence boundary; no orders."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_admission_fence.replay import load_inputs, receipt_bytes, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        q=subs.add_parser(action)
        for name in ("fixture","chain-plan"):
            q.add_argument("--"+name,type=Path,required=True)
            q.add_argument("--expected-"+name+"-sha256",required=True)
        q.add_argument("--source-dir",type=Path,required=True)
        if action=="run":
            q.add_argument("--out",type=Path,required=True)
        else:
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    a=p.parse_args()
    try:
        inputs=load_inputs(a.fixture,a.expected_fixture_sha256,a.chain_plan,a.expected_chain_plan_sha256,a.source_dir)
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
        print(f"generated registry review refused: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
