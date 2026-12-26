"""Aggregate or reverify a local prospective UX task exercise."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import ux_task_experiment as ux  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=commands.add_parser(name)
        for key in ("output","protocol","observations"):
            cmd.add_argument("--"+key,type=Path,required=True)
        for key in ("protocol","observations"):
            cmd.add_argument("--expected-"+key+"-sha256",required=True)
        if name=="verify":
            cmd.add_argument("--expected-receipt-sha256",required=True)
    a=parser.parse_args()
    args=(a.protocol,a.expected_protocol_sha256,a.observations,a.expected_observations_sha256)
    try:
        result=ux.create(a.output,*args) if a.command=="create" else ux.verify(a.output,a.expected_receipt_sha256,*args)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,RecursionError):
        print('{"error":"ux_task_experiment_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
