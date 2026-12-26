"""Create, verify, and resume pinned generated forward-paper checkpoints locally."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.forward_checkpoint.core import (  # noqa: E402
    MAX_CHECKPOINT_BYTES,
    MAX_CONTINUATION_BYTES,
    checkpoint,
    checkpoint_bytes,
    continuation_bytes,
    resume,
)
from quantai.forward_checkpoint.local import load_checkpoint, verify_continuation, write_new  # noqa: E402
from quantai.forward_paper.replay import load_pair  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("checkpoint","verify-checkpoint","resume","verify-resume"):
        q=sub.add_parser(action)
        q.add_argument("--signals",type=Path,required=True)
        q.add_argument("--expected-signals-sha256",required=True)
        q.add_argument("--quotes",type=Path,required=True)
        q.add_argument("--expected-quotes-sha256",required=True)
        if action=="checkpoint":
            q.add_argument("--cutoff",required=True)
            q.add_argument("--out",type=Path,required=True,help="fresh local checkpoint file")
        else:
            q.add_argument("--checkpoint",type=Path,required=True)
            q.add_argument("--expected-checkpoint-sha256",required=True)
            if action=="resume":
                q.add_argument("--out",type=Path,required=True,help="fresh local continuation receipt")
            elif action=="verify-resume":
                q.add_argument("--receipt",type=Path,required=True)
                q.add_argument("--expected-receipt-sha256",required=True)
    args=p.parse_args()
    try:
        s,q=load_pair(args.signals,args.expected_signals_sha256,args.quotes,args.expected_quotes_sha256)
        pins=(args.expected_signals_sha256,args.expected_quotes_sha256)
        if args.action=="checkpoint":
            value=checkpoint(s,q,*pins,args.cutoff)
            raw=checkpoint_bytes(value)
            digest=write_new(args.out,raw,maximum=MAX_CHECKPOINT_BYTES)
            print({"file_sha256":digest,"bytes":len(raw)})
            return 0
        saved=load_checkpoint(args.checkpoint,args.expected_checkpoint_sha256)
        if args.action=="verify-checkpoint":
            rebuilt=checkpoint(s,q,*pins,saved["cutoff_at"])
            if checkpoint_bytes(rebuilt)!=checkpoint_bytes(saved):
                raise ValueError("original inputs differ from exact checkpoint")
            print({"verified":True,"checkpoint_sha256":saved["checkpoint_sha256"]})
            return 0
        value=resume(saved,args.expected_checkpoint_sha256,s,q,*pins)
        if args.action=="resume":
            raw=continuation_bytes(value)
            digest=write_new(args.out,raw,maximum=MAX_CONTINUATION_BYTES)
            print({"file_sha256":digest,"bytes":len(raw)})
        else:
            checked=verify_continuation(args.receipt,args.expected_receipt_sha256,value)
            print({"verified":True,"continuation_sha256":checked["continuation_sha256"]})
    except (ValueError,OSError,ArithmeticError) as exc:
        print(f"local forward checkpoint rejected: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
