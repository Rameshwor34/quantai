"""Create or reverify local source rights and dependency metadata routing."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import source_rights_review as review  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=sub.add_parser(name)
        for field in ("directory","repo","inventory"):
            cmd.add_argument("--"+field,type=Path,required=True)
        cmd.add_argument("--revision",required=True)
        cmd.add_argument("--inventory-sha256",required=True)
        cmd.add_argument("--include-private-details",action="store_true")
        if name=="verify":
            cmd.add_argument("--expected-private-proof-sha256",required=True)
    a=parser.parse_args()
    args=(a.repo,a.revision,a.inventory,a.inventory_sha256)
    try:
        result=(review.create(a.directory,*args,include_private=a.include_private_details) if a.command=="create" else
                review.verify(a.directory,a.expected_private_proof_sha256,*args,include_private=a.include_private_details))
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError,subprocess.SubprocessError):
        print('{"error":"source_rights_review_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
