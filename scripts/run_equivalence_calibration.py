"""Print bounded synthetic practical-equivalence calibration."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.equivalence_calibration import run_equivalence_calibration, verify_equivalence_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_equivalence_calibration()
    if not verify_equivalence_receipt(receipt):
        raise ValueError("equivalence receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
