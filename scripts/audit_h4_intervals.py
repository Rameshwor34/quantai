"""Print complete-month H4 empirical interval audit, aggregate JSON only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.mine.h4_intervals import run_local_interval_audit  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily",type=Path,required=True)
    parser.add_argument("--monthly",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(run_local_interval_audit(args.daily,args.monthly),indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
