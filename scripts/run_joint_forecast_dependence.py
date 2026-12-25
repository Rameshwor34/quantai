"""Print bounded synthetic joint forecast dependence diagnostics."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.joint_forecast_dependence import run_joint_dependence, verify_joint_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    receipt=run_joint_dependence()
    if not verify_joint_receipt(receipt):
        raise ValueError("joint forecast receipt invalid")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
