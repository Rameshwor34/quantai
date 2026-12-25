"""Offline attested decision-clock replay or independent source audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.equity_asof_replay import audit_replay, write_replay  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "audit"))
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scope", choices=("synthetic_fixture", "authorized_local_response"))
    args = parser.parse_args()
    try:
        if args.mode == "build":
            if not args.scope:
                parser.error("build requires explicit source scope")
            result = write_replay(args.input_root, args.output, scope=args.scope)
        else:
            result = audit_replay(args.input_root, args.output)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "real_market_evidence_admitted": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
