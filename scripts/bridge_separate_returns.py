"""Describe, create or verify the local neutral two-file strategy integration."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import separate_return_integration as bridge  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("describe")
    for cmd in ("create","verify"):
        q=sub.add_parser(cmd)
        q.add_argument("--directory",type=Path,required=True)
        for name in ("strategy","benchmark","declarations"):
            q.add_argument("--"+name,type=Path,required=True)
            q.add_argument("--"+name+"-sha256",required=True)
        if cmd=="verify":
            q.add_argument("--expected-private-proof-sha256",required=True)
    a=p.parse_args()
    try:
        if a.command=="describe":
            result=bridge.contract()
        else:
            args=(a.strategy,a.strategy_sha256,a.benchmark,a.benchmark_sha256,a.declarations,a.declarations_sha256)
            result=(bridge.create(a.directory,*args) if a.command=="create" else
                    bridge.verify(a.directory,a.expected_private_proof_sha256,*args))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError):
        print('{"error":"separate_return_integration_rejected","action":"Check pinned local neutral CSV inputs, explicit declarations and exact date support."}',file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
