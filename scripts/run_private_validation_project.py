"""Run or verify a local customer-controlled private validation project."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.research.private_validation_project import run_project, verify_project  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="fresh local directory; explicit source pins")
    verify = commands.add_parser("verify", help="recompose from original pinned private sources")
    for cmd in run, verify:
        cmd.add_argument("--manifest", type=Path, required=True)
        cmd.add_argument("--expected-manifest-sha256", required=True)
    run.add_argument("--out", type=Path, required=True)
    verify.add_argument("--directory", type=Path, required=True)
    verify.add_argument("--expected-project-run-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = (run_project(args.manifest, args.expected_manifest_sha256, args.out)
                  if args.action == "run" else verify_project(
                      args.manifest, args.expected_manifest_sha256, args.directory, args.expected_project_run_sha256))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (OSError, ValueError, ArithmeticError, TypeError, KeyError, RecursionError):
        # Inputs and native exception messages may contain private identifiers.
        print('{"error":"private_project_rejected"}', file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
