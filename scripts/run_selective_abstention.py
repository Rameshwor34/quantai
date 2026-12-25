"""Print bounded synthetic selective prediction and abstention diagnostics."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.selective_abstention import run_selective_study, verify_selective_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_selective_study()
    if not verify_selective_receipt(receipt):
        raise ValueError("selective study receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
