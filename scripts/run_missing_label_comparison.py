"""Print bounded synthetic informative missing-label forecast comparison."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.missing_label_comparison import run_missing_label_study, verify_missing_label_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_missing_label_study()
    if not verify_missing_label_receipt(receipt):
        raise ValueError("missing label receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
