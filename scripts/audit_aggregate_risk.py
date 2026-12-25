"""Run the pinned synthetic risk report; stdout only, no data changes."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root",type=Path,default=ROOT/"apps/web/public/data/returns")
    args=parser.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.portfolio.aggregate_benchmark import aggregate_risk_benchmark
    print(json.dumps(aggregate_risk_benchmark(args.panel_root),sort_keys=True,allow_nan=False,indent=2))


if __name__=="__main__":
    main()
