"""Audit the pinned three-file U.S. Treasury archive pilot (read-only, aggregate output)."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.treasury_macro import audit_treasury_macro  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path, help="explicit local folder with pinned CSVs and receipt")
    args = parser.parse_args()
    try:
        result = audit_treasury_macro(args.source_dir)
        print(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False))
    except (ValueError, OSError, TypeError, KeyError, csv.Error) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
