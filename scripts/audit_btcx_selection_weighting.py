"""Generated selection-weighting witness; no external data or training."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--draws",type=int,default=120,help="bounded repeated synthetic label masks")
    args=ap.parse_args()
    from quantai.btcx.selection_weighting import run_generated_campaign

    print(json.dumps(run_generated_campaign(draws=args.draws),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
