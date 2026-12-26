"""Build or verify a strictly local generated buyer share-preview."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import buyer_share_preview as preview  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=sub.add_parser(name)
        for field in ("directory","manifest","readiness-dir","acceptance-dir","archive","repo","rehearsal-dir",
                      "capability-dir","ux-receipt","ux-protocol","ux-observations","source-policy"):
            cmd.add_argument("--"+field,type=Path,required=True)
        cmd.add_argument("--manifest-sha256",required=True)
        if name=="verify":
            cmd.add_argument("--expected-private-proof-sha256",required=True)
    a=parser.parse_args()
    e=preview.Evidence(a.manifest,a.manifest_sha256,a.readiness_dir,a.acceptance_dir,a.archive,a.repo,a.rehearsal_dir,
                       a.capability_dir,a.ux_receipt,a.ux_protocol,a.ux_observations,a.source_policy)
    try:
        result=preview.create(a.directory,e) if a.command=="create" else preview.verify(a.directory,a.expected_private_proof_sha256,e)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError,
            subprocess.SubprocessError,zipfile.BadZipFile):
        print('{"error":"buyer_share_preview_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
