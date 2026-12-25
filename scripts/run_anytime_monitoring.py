"""Print bounded synthetic sequential monitoring comparison."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.anytime_monitoring import run_monitoring_study, verify_monitoring_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_monitoring_study()
    if not verify_monitoring_receipt(receipt):
        raise ValueError("monitoring receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
