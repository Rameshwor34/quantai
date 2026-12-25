"""Build or verify a host-specific observed dependency version snapshot, no installation."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.runtime_snapshot import verify_runtime_snapshot, write_runtime_snapshot  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--lock", type=Path, default=ROOT/"requirements.lock")
    build.add_argument("--project", type=Path, default=ROOT/"pyproject.toml")
    build.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("folder", type=Path)
    verify.add_argument("--expected-receipt-sha256")
    args = p.parse_args()
    result = (write_runtime_snapshot(args.lock,args.project,args.out) if args.command=="build"
              else verify_runtime_snapshot(args.folder,expected_receipt_sha256=args.expected_receipt_sha256))
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
