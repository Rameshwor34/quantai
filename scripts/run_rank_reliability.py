"""Print bounded synthetic rank reliability and group neutrality diagnostics."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.rank_reliability import run_rank_reliability, verify_rank_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_rank_reliability()
    if not verify_rank_receipt(receipt):
        raise ValueError("rank reliability receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
