"""Run the generated bi-temporal graph witness; no external input or raw output."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.parse_args()
    from quantai.btcx.as_issued_graph import synthetic_witness

    print(json.dumps(synthetic_witness(),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
