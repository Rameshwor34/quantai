"""Print aggregate-only exploratory execution receipt; never publish or write data."""
from __future__ import annotations

import json
from pathlib import Path

from quantai.backtest.execution_study import run_execution_study


def main() -> None:
    directory = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"
    print(json.dumps(run_execution_study(directory), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
