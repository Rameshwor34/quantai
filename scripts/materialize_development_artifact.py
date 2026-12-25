"""Build or independently verify a development-only local recovered artifact."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.development_artifact import build_development_artifact, verify_development_artifact  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    build=subs.add_parser("build")
    build.add_argument("--raw",type=Path,required=True)
    build.add_argument("--checkpoint",type=Path,required=True)
    build.add_argument("--destination",type=Path,required=True)
    verify=subs.add_parser("verify")
    verify.add_argument("--directory",type=Path,required=True)
    verify.add_argument("--expected-receipt-sha256")
    args=parser.parse_args()
    result=(build_development_artifact(args.raw,args.checkpoint,args.destination) if args.command=="build"
            else verify_development_artifact(args.directory,expected_receipt_sha256=args.expected_receipt_sha256))
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
