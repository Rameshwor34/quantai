"""Create/verify a bounded aggregate JUnit test-evidence receipt."""

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.test_validation_receipt import produce_receipt, verify_receipt  # noqa: E402


def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    create=sub.add_parser("create")
    create.add_argument("--repo",type=Path,default=ROOT)
    create.add_argument("--revision",required=True)
    create.add_argument("--unit-junit",type=Path,required=True)
    create.add_argument("--leakage-junit",type=Path,required=True)
    create.add_argument("--out",type=Path,required=True)
    create.add_argument("--profile",choices=["targeted-smoke","full-ci"],default="targeted-smoke")
    verify=sub.add_parser("verify")
    verify.add_argument("file",type=Path)
    verify.add_argument("--expected-sha256")
    verify.add_argument("--unit-junit",type=Path)
    verify.add_argument("--leakage-junit",type=Path)
    args=p.parse_args()
    if args.command=="create":
        result=produce_receipt(args.repo,args.revision,args.unit_junit,args.leakage_junit,profile=args.profile)
        with args.out.open("xb") as out:
            out.write(json.dumps(result,indent=2,sort_keys=True,allow_nan=False).encode()+b"\n")
    else:
        result=verify_receipt(args.file,expected_sha256=args.expected_sha256,
                              unit=args.unit_junit,leakage=args.leakage_junit)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
