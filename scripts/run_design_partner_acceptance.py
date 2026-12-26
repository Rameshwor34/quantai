"""Run or verify an offline design-partner acceptance rehearsal."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import design_partner_acceptance as kit  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("run", "verify"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--directory", type=Path, required=True)
        source = cmd.add_mutually_exclusive_group(required=True)
        source.add_argument("--generated-demo", action="store_true")
        source.add_argument("--manifest", type=Path)
        cmd.add_argument("--expected-manifest-sha256")
        if name == "verify":
            cmd.add_argument("--expected-completion-sha256", required=True)
    args = parser.parse_args()
    try:
        if (args.manifest is None) != (args.expected_manifest_sha256 is None):
            raise ValueError("manifest and independent pin must be paired")
        result = (kit.run(args.directory, args.manifest, args.expected_manifest_sha256)
                  if args.action == "run" else kit.verify(args.directory, args.expected_completion_sha256,
                                                          args.manifest, args.expected_manifest_sha256))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, ArithmeticError, TypeError, KeyError, RecursionError):
        print('{"error":"design_partner_acceptance_rejected"}', file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
