"""Print static multi-bar bounds and causal repeated-target synthetic audit."""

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
    from quantai.portfolio.multibar_execution import run_multibar_study

    print(json.dumps(run_multibar_study(args.panel_root),indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
