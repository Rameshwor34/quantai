"""Build or verify the aggregate-only completed graph replay witness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.registered_graph_summary import build_summary, read_pinned, validate_summary  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build")
    b.add_argument("--final",type=Path,required=True)
    b.add_argument("--family",type=Path,required=True)
    b.add_argument("--final-sha256",required=True)
    b.add_argument("--family-sha256",required=True)
    b.add_argument("--checkpoint-sha256",required=True)
    b.add_argument("--frozen-revision",required=True)
    b.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify")
    v.add_argument("--summary",type=Path,required=True)
    v.add_argument("--expected-sha256",required=True)
    a=p.parse_args()
    if a.command=="build":
        result=build_summary(a.final,a.family,final_sha256=a.final_sha256,family_sha256=a.family_sha256,
                             checkpoint_sha256=a.checkpoint_sha256,frozen_revision=a.frozen_revision)
        with a.out.open("xb") as f:
            f.write(json.dumps(result,indent=2,sort_keys=True,allow_nan=False).encode()+b"\n")
        result=validate_summary(result)
    else:
        result=validate_summary(read_pinned(a.summary,a.expected_sha256))
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
