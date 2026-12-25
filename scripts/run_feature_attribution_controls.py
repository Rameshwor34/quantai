"""Print bounded synthetic correlated-feature attribution controls."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.feature_attribution_controls import run_feature_attribution, verify_attribution_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_feature_attribution()
    if not verify_attribution_receipt(receipt):
        raise ValueError("feature attribution receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
