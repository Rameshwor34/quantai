"""Read-only aggregate membership-vintage sensitivity over common reconstructed sessions."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.equity_membership_vintage import audit_membership_vintages  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--source-data-dir", required=True, type=Path)
    parser.add_argument("--archive-history", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = audit_membership_vintages(args.bundle, args.source_data_dir, args.archive_history)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "real_training_or_trading_run": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
