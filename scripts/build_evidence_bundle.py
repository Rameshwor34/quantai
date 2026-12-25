"""Create/verify a deterministic documentation-only QuantAI evidence bundle."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.evidence_bundle import MAX_ENTRY, MAX_TOTAL, build_bundle, verify_bundle  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("--repo", type=Path, default=ROOT)
    build.add_argument("--revision", required=True)
    build.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("file", type=Path)
    verify.add_argument("--expected-sha256")
    args = p.parse_args()
    if args.action == "build":
        payload = build_bundle(args.repo, args.revision)
        result = verify_bundle(payload)
        with args.out.open("xb") as out:
            out.write(payload)
    else:
        if args.file.stat().st_size > MAX_TOTAL + MAX_ENTRY:
            raise ValueError("bundle exceeds resource cap")
        result = verify_bundle(args.file.read_bytes(), expected_sha256=args.expected_sha256)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
