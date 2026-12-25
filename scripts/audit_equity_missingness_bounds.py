"""Read-only fixed-year conditional missingness bounds for verified local equity reconstruction."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.equity_missingness_bounds import audit_missingness  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--source-data-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = audit_missingness(args.bundle, args.source_data_dir)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "model_or_trading_run": False}, sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
