"""Replay a bounded generated observation-recovery rehearsal; no provider or network."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from review_market_capture import read_capture  # noqa: E402

from quantai.data.market_snapshot_recovery import replay_recovery  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--expected-raw-sha256", required=True)
    parser.add_argument("--expected-snapshot-pin", action="append", default=[],
                        help="Independently retained normalized snapshot/header SHA-256; repeatable")
    parser.add_argument("--cutoff-utc", required=True)
    args = parser.parse_args()
    try:
        result = replay_recovery(read_capture(args.source), expected_raw_sha256=args.expected_raw_sha256,
                                 expected_snapshot_pins=args.expected_snapshot_pin, cutoff_utc=args.cutoff_utc)
    except (OSError, TypeError, ValueError, ArithmeticError):
        print(json.dumps({"status": "blocked", "scope": "invalid generated replay input"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    # A legitimate withheld instrument is an evidence result, not a CLI parse error.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
