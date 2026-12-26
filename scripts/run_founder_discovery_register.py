"""Create or verify an offline founder-discovery summary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research import founder_discovery_register as register  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("create", "verify"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--expected-summary-sha256")
    args = parser.parse_args()
    try:
        if args.command == "create" and args.expected_summary_sha256 is None:
            result = register.create(args.directory, args.source, args.source_sha256)
        elif args.command == "verify" and args.expected_summary_sha256 is not None:
            result = register.verify(args.directory, args.expected_summary_sha256, args.source, args.source_sha256)
        else:
            raise ValueError("incorrect pin arguments")
    except (ValueError, OSError, RecursionError, TypeError):
        print('{"error":"founder_discovery_register_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
