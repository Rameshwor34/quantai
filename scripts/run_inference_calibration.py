"""Print bounded, exploratory finite-sample calibration study."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.inference_calibration import run_calibration, verify_calibration  # noqa: E402


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    report=run_calibration()
    if not verify_calibration(report):
        raise ValueError("calibration receipt failed verification")
    print(json.dumps(report,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
