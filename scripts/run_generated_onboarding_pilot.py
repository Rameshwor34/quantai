"""Run or independently verify the six fixed generated onboarding demonstrations."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.pilot_onboarding import run_pilot, verify_pilot  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="new private directory, fixed generated fixtures only")
    run.add_argument("--out", required=True, type=Path)
    verify = commands.add_parser("verify", help="exact local recomposition and inventory check")
    verify.add_argument("--directory", required=True, type=Path)
    verify.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = (run_pilot(args.out) if args.action == "run" else
                  verify_pilot(args.directory, args.expected_manifest_sha256))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, ArithmeticError, TypeError, KeyError, RecursionError):
        print('{"error":"generated_pilot_rejected"}', file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
