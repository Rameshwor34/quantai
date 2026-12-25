"""Offline causal feature/target fixture construction and independent audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.equity_causal_dataset import audit_separated, write_separated  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "audit"))
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scope", choices=("synthetic_fixture", "authorized_local_response"))
    parser.add_argument("--lookback", type=int)
    parser.add_argument("--horizon", type=int)
    parser.add_argument("--evaluation-cutoff")
    args = parser.parse_args()
    try:
        if args.mode == "build":
            if not all((args.scope, args.lookback, args.horizon, args.evaluation_cutoff)):
                parser.error("build requires scope, lookback, horizon and evaluation cutoff")
            result = write_separated(args.input_root, args.output, scope=args.scope, lookback=args.lookback,
                                     horizon=args.horizon, evaluation_cutoff=args.evaluation_cutoff)
        else:
            result = audit_separated(args.input_root, args.output)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "real_market_evidence_admitted": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
