"""Local generated immutable journal, no execution or real account."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper_admission_journal.journal import create, fork_torn, prepare, recover, verify  # noqa: E402
from quantai.paper_admission_journal.replay import advance, anchor, load_inputs, receipt_bytes, verify_receipt  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="action",required=True)
    for action in ("create","verify","prepare","recover","advance","fork","receipt","verify-receipt"):
        q=subs.add_parser(action)
        q.add_argument("--plan",type=Path,required=True)
        q.add_argument("--expected-plan-sha256",required=True)
        q.add_argument("--fixture",type=Path,required=True)
        q.add_argument("--journal",type=Path,required=True)
        if action!="create":
            q.add_argument("--ordinal",type=int,required=True)
        if action=="advance":
            q.add_argument("--target-ordinal",type=int,required=True)
        if action=="fork":
            q.add_argument("--target",type=Path,required=True)
        if action=="receipt":
            q.add_argument("--out",type=Path,required=True)
        if action=="verify-receipt":
            q.add_argument("--receipt",type=Path,required=True)
            q.add_argument("--expected-receipt-sha256",required=True)
    a=p.parse_args()
    try:
        inputs=load_inputs(a.plan,a.expected_plan_sha256,a.fixture)
        plan,_,data,fp=inputs
        if a.action=="create":
            state=create(a.journal,data,fp)
            if state["tip_sha256"]!=anchor(plan,0):
                raise ValueError("genesis anchor differs")
        elif a.action=="advance":
            state=advance(a.journal,inputs,a.ordinal,a.target_ordinal)
        else:
            prior=anchor(plan,a.ordinal)
            if a.action=="verify":
                state=verify(a.journal,data,fp,a.ordinal,prior)
            elif a.action=="prepare":
                next_tip=anchor(plan,a.ordinal+1)
                state=prepare(a.journal,data,fp,a.ordinal,prior)
                if state["prepared_next_tip_sha256"]!=next_tip:
                    raise ValueError("prepared next anchor differs")
            elif a.action=="recover":
                state=recover(a.journal,data,fp,a.ordinal,prior,anchor(plan,a.ordinal+1))
            elif a.action=="fork":
                state=fork_torn(a.journal,a.target,data,fp,a.ordinal,prior)
            elif a.action=="receipt":
                raw=receipt_bytes(a.journal,inputs,a.ordinal)
                path=_checked_local_path(a.out,exists=False)
                if path.is_relative_to(a.journal.absolute()):
                    raise ValueError("receipt output must not be within journal directory")
                with path.open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                pin=hashlib.sha256(raw).hexdigest()
                verify_receipt(path,pin,a.journal,inputs,a.ordinal)
                state={"file_sha256":pin,"bytes":len(raw)}
            else:
                state=verify_receipt(a.receipt,a.expected_receipt_sha256,a.journal,inputs,a.ordinal)
        print(state)
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"generated journal operation refused: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
