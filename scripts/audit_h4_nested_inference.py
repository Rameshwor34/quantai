"""Print read-only complete-month nested H4 forecast robustness receipt."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily",type=Path,required=True)
    parser.add_argument("--monthly",type=Path,required=True)
    args=parser.parse_args()
    from quantai.mine.h4_nested_inference import run_nested_h4_study

    print(json.dumps(run_nested_h4_study(args.daily,args.monthly),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
