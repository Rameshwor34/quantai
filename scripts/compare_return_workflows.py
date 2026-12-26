"""Describe and verify the shared neutral return contract across both existing workflows."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import return_workflow_parity as parity  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("describe")
    for cmd in ("create","verify"):
        q=sub.add_parser(cmd)
        q.add_argument("--directory",type=Path,required=True)
        for name in ("strategy","benchmark","ledger","config"):
            q.add_argument("--"+name,type=Path,required=True)
            q.add_argument("--"+name+"-sha256",required=True)
        if cmd=="verify":
            q.add_argument("--expected-private-proof-sha256",required=True)
    a=p.parse_args()
    try:
        if a.command=="describe":
            result=parity.contract()
        else:
            args=(a.strategy,a.strategy_sha256,a.benchmark,a.benchmark_sha256,a.ledger,a.ledger_sha256,
                  a.config,a.config_sha256)
            result=(parity.create(a.directory,*args) if a.command=="create" else
                    parity.verify(a.directory,a.expected_private_proof_sha256,*args))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError):
        print('{"error":"shared_return_parity_rejected","action":"Check common fixed-decimal fraction contract, exact caller ledger, role declarations and independent source pins."}',file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
