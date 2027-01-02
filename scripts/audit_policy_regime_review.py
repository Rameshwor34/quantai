"""Print official policy-regime witnesses; optional private pinned BIS crosscheck."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.policy_regime_review import bis_review, official_review  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args = parser.parse_args()
    try:
        result = bis_review(args.source_dir) if args.source_dir else official_review()
        print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, csv.Error, zipfile.BadZipFile) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
