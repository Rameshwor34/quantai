"""Build a local offline wheel witness or validate a wheel RECORD; no uploads."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.package_witness import build_local_wheel, compare_package_builds, verify_wheel  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("--repo", type=Path, default=ROOT)
    build.add_argument("--revision", required=True)
    build.add_argument("--out-dir", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("wheel", type=Path)
    compare = sub.add_parser("compare-builds")
    compare.add_argument("first", type=Path)
    compare.add_argument("second", type=Path)
    args = p.parse_args()
    if args.action == "build":
        result = build_local_wheel(args.repo, args.revision, args.out_dir)
    elif args.action == "verify":
        result = verify_wheel(args.wheel)
    else:
        result = compare_package_builds(args.first, args.second)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if args.action == "compare-builds" and not result["byte_identical"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
