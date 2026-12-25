"""Export and independently replay a declared CycloneDX 1.6 dependency inventory."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.dependency_inventory import build_inventory, encode, sha, verify_inventory  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build")
    b.add_argument("--repo",type=Path,default=ROOT)
    b.add_argument("--revision",required=True)
    b.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify")
    v.add_argument("--repo",type=Path,default=ROOT)
    v.add_argument("--file",type=Path,required=True)
    v.add_argument("--expected-sha256",required=True)
    a=p.parse_args()
    if a.command=="build":
        blob=encode(build_inventory(a.repo,a.revision))
        with a.out.open("xb") as f:
            f.write(blob)
        result=verify_inventory(a.repo,a.out,sha(blob))
    else:
        result=verify_inventory(a.repo,a.file,a.expected_sha256)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
