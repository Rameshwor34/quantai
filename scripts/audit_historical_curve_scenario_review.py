"""Private local Treasury stress windows using independently pinned archive."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.historical_curve_scenario_review import audit  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    a = p.parse_args()
    try:
        print(json.dumps(audit(a.source_dir), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
