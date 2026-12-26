"""Create or verify a static local review of pinned private project receipts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research.private_project_html_review import verify_review, write_review  # noqa: E402


def main(argv: list[str] | None=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="action",required=True)
    create=commands.add_parser("create",help="new private static HTML, outside receipt directory")
    verify=commands.add_parser("verify",help="independently pinned exact HTML and native receipt verification")
    for cmd in (create,verify):
        cmd.add_argument("--directory",type=Path,required=True)
        cmd.add_argument("--expected-project-run-sha256",required=True)
        cmd.add_argument("--original-manifest",type=Path)
        cmd.add_argument("--expected-original-manifest-sha256")
        cmd.add_argument("--include-metrics",action="store_true",help="opt in to selected sensitive financial aggregate values")
    create.add_argument("--out",type=Path,required=True)
    verify.add_argument("--html",type=Path,required=True)
    verify.add_argument("--expected-html-sha256",required=True)
    args=parser.parse_args(argv)
    kw={"original_manifest":args.original_manifest,"original_pin":args.expected_original_manifest_sha256,
        "include_metrics":args.include_metrics}
    try:
        result=(write_review(args.out,args.directory,args.expected_project_run_sha256,**kw)
                if args.action=="create" else verify_review(args.html,args.expected_html_sha256,args.directory,
                    args.expected_project_run_sha256,**kw))
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (OSError,ValueError,ArithmeticError,TypeError,KeyError,RecursionError):
        print('{"error":"private_html_review_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
