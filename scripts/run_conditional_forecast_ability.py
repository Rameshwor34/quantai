"""Print bounded synthetic conditional forecast ability diagnostics."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.conditional_forecast_ability import run_conditional_study, verify_conditional_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_conditional_study()
    if not verify_conditional_receipt(receipt):
        raise ValueError("conditional forecast receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
