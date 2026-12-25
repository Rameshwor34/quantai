"""Print a bounded training-only robust allocation research receipt."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.portfolio.robust_allocation import run_robust_allocation_study  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root",type=Path,default=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns")
    args=parser.parse_args()
    print(json.dumps(run_robust_allocation_study(args.panel_root),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
