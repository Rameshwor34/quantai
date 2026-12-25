"""Print aggregate-only exploratory execution receipt; never publish or write data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root", type=Path, default=ROOT / "apps/web/public/data/returns")
    args = parser.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.backtest.execution_study import run_execution_study
    print(json.dumps(run_execution_study(args.panel_root), sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
