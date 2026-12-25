"""Print bounded synthetic rare-tail VaR and expected-shortfall verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.rare_tail_verification import run_rare_tail_study, verify_rare_tail_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_rare_tail_study()
    if not verify_rare_tail_receipt(receipt):
        raise ValueError("rare-tail verification receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
