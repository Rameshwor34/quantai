"""Print conditional synthetic post-cost target-distance brackets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root",type=Path,default=ROOT/"apps/web/public/data/returns")
    args=parser.parse_args()
    from quantai.portfolio.target_distance_bounds import run_target_distance_study

    print(json.dumps(run_target_distance_study(args.panel_root),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
