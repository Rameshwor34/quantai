"""Create or verify the private standalone generated QuantAI product overview."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.research import generated_product_overview as overview  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--journey-dir", required=True, type=Path)
    p.add_argument("--journey-sha256", required=True)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-report-sha256")
    a = p.parse_args()
    try:
        result = (overview.verify(a.journey_dir, a.journey_sha256, a.output, a.verify_report_sha256)
                  if a.verify_report_sha256 else overview.create(a.journey_dir, a.journey_sha256, a.output))
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Generated product overview refused: check local source pins, exact replay and fresh report destination.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
