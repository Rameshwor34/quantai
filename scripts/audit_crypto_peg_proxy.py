"""Offline aggregate sensitivity of monthly crypto membership to a USD price-peg proxy."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.crypto_peg_proxy import (  # noqa: E402
    aggregate_sensitivity,
    load_local_candidates,
    monthly_peg_sensitivity,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-dir", required=True, type=Path)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--top-n", type=int, default=40)
    parser.add_argument("--assets", nargs="+", help="optional predefined subset of source file stems")
    args = parser.parse_args()
    prices, volume, source = load_local_candidates(args.csv_dir, assets=set(args.assets) if args.assets else None)
    study = monthly_peg_sensitivity(prices, volume, start=args.start, end=args.end, top_n=args.top_n)
    result = aggregate_sensitivity(study, prices, volume)
    result["source_inventory"] = source
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
