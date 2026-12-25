"""Verify a saved registered BTC-X calibration snapshot, without training or publishing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.calibration_receipt import audit_checkpoint  # noqa: E402


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkpoint",required=True)
    ap.add_argument("--node-parquet",required=True,help="independent existing original node parquet")
    args=ap.parse_args()
    print(json.dumps(audit_checkpoint(args.checkpoint,node_parquet=args.node_parquet),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
