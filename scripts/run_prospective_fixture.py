"""Print synthetic prospective-style aggregate audit or one full receipt."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.validate.prospective_contract import COEFFICIENTS, SEEDS, run_family, run_fixture, verify_fixture  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,choices=SEEDS)
    parser.add_argument("--scenario",choices=tuple(COEFFICIENTS))
    args=parser.parse_args()
    if (args.seed is None)!=(args.scenario is None):
        parser.error("seed and scenario must be supplied together")
    if args.seed is None:
        result=run_family()
    else:
        result=run_fixture(args.seed,args.scenario)
        verify_fixture(result,expected_forecast_sha256=result["forecast_sha256"])
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
