"""Offline attested equity fixture build or independent replay. Never fetches market data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.attested_equity_panel import audit_panel, write_panel  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "audit"))
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--cutoff")
    parser.add_argument("--scope", choices=("synthetic_fixture", "authorized_local_response"))
    args = parser.parse_args()
    try:
        if args.mode == "build":
            if not all((args.start, args.end, args.cutoff, args.scope)):
                parser.error("build requires start, end, cutoff and scope")
            result = write_panel(args.input_root, args.output, start=args.start, end=args.end, cutoff=args.cutoff, scope=args.scope)
        else:
            result = audit_panel(args.input_root, args.output)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "real_market_evidence_admitted": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
