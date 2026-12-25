"""Read-only local Coin Metrics complete-month forecast robustness receipt."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.mine.h4_robustness import replay_local_h4  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily",type=Path,required=True)
    parser.add_argument("--monthly",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(replay_local_h4(args.daily,args.monthly),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
