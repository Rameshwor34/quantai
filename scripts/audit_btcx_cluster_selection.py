"""Generated graph-cluster selection uncertainty witness; no real data."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--draws", type=int, default=300)
    args = ap.parse_args()
    from quantai.btcx.cluster_selection import run_generated_campaign
    print(json.dumps(run_generated_campaign(args.draws), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
