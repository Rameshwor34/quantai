"""Create or reverify a private local buyer readiness evidence checklist."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import buyer_readiness_review as review  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cmd=commands.add_parser(name)
        for field in ("directory","acceptance-dir","archive","repo","rehearsal-dir"):
            cmd.add_argument("--"+field,type=Path,required=True)
        for field in ("acceptance-sha256","archive-sha256","revision","rehearsal-sha256"):
            cmd.add_argument("--"+field,required=True)
        cmd.add_argument("--original-manifest",type=Path)
        cmd.add_argument("--expected-original-manifest-sha256")
        if name=="verify":
            cmd.add_argument("--expected-review-sha256",required=True)
    a=parser.parse_args()
    try:
        args=(a.acceptance_dir,a.acceptance_sha256,a.archive,a.archive_sha256,
              a.repo,a.revision,a.rehearsal_dir,a.rehearsal_sha256)
        kw=dict(original_manifest=a.original_manifest,original_pin=a.expected_original_manifest_sha256)
        result=(review.create(a.directory,*args,**kw) if a.command=="create" else
                review.verify(a.directory,a.expected_review_sha256,*args,**kw))
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError,
            subprocess.SubprocessError,zipfile.BadZipFile):
        print('{"error":"buyer_readiness_review_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
