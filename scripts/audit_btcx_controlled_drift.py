"""Execute generated toy latent-mask/drift witness; stdout aggregate JSON only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.controlled_drift import run_controlled_campaign  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes-per-step",type=int,default=60)
    parser.add_argument("--budget",type=int,default=10)
    args=parser.parse_args()
    print(json.dumps(run_controlled_campaign(nodes_per_step=args.nodes_per_step,budget=args.budget),
                     indent=2,allow_nan=False))


if __name__=="__main__":
    main()
