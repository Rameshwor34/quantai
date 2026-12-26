"""Create or verify a local hypothetical pilot pricing unit economics calculation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import pilot_unit_economics as calc  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=sub.add_parser(name)
        cmd.add_argument("--directory",type=Path,required=True)
        cmd.add_argument("--scenario",type=Path,required=True)
        cmd.add_argument("--scenario-sha256",required=True)
        if name=="verify":
            cmd.add_argument("--expected-receipt-sha256",required=True)
    a=parser.parse_args()
    try:
        result=(calc.create(a.directory,a.scenario,a.scenario_sha256) if a.command=="create" else
                calc.verify(a.directory,a.expected_receipt_sha256,a.scenario,a.scenario_sha256))
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError):
        print('{"error":"pilot_unit_economics_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
