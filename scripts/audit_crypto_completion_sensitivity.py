"""Offline aggregate Coin Metrics completion-time sensitivity; no data retrieval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.crypto_completion_sensitivity import (  # noqa: E402
    aggregate_completion_sensitivity,
    load_local_completion_archive,
    monthly_completion_sensitivity,
)
from quantai.data.equity_provenance import lineage_digest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-dir", required=True, type=Path)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--top-n", type=int, default=40)
    parser.add_argument("--assets", nargs="+", help="optional predefined local file stems")
    args = parser.parse_args()
    try:
        sources, inventory = load_local_completion_archive(args.csv_dir, assets=set(args.assets) if args.assets else None)
        study = monthly_completion_sensitivity(sources, start=args.start, end=args.end, top_n=args.top_n)
        report = aggregate_completion_sensitivity(study, sources)
        report["source_inventory"] = inventory
        report["aggregate_sha256"] = lineage_digest(report)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
