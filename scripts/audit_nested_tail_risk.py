"""Print static and nested finite synthetic scenario-tree ES diagnostics."""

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
    from quantai.portfolio.nested_tail_risk import run_nested_tail_study

    print(json.dumps(run_nested_tail_study(args.panel_root),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
