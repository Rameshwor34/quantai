"""Audit or reverify a local static packaged route/asset graph and offline GETs."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import static_package_acceptance as audit  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=sub.add_parser(name)
        for field in ("output","root","repo"):
            cmd.add_argument("--"+field,type=Path,required=True)
        cmd.add_argument("--revision",required=True)
        cmd.add_argument("--base-path",required=True)
        if name=="verify":
            cmd.add_argument("--expected-receipt-sha256",required=True)
    a=parser.parse_args()
    args=(a.root,a.repo,a.revision,a.base_path)
    try:
        result=audit.create(a.output,*args) if a.command=="create" else audit.verify(a.output,a.expected_receipt_sha256,*args)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError,subprocess.SubprocessError,
            ET.ParseError):
        print('{"error":"static_package_acceptance_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
