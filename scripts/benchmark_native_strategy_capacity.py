"""Measure or verify fixed local generated native strategy SDK capacity (no real data)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import native_strategy_capacity as capacity  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--verify-stable-sha256")
    p.add_argument("--verify-observations-sha256")
    p.add_argument("--worker",type=int,help=argparse.SUPPRESS)
    a=p.parse_args()
    try:
        if a.worker is not None:
            if any(x is not None for x in (a.output_dir,a.verify_stable_sha256,a.verify_observations_sha256)):
                raise ValueError("isolated worker only")
            result=capacity.worker(a.worker)
        elif a.output_dir is None:
            raise ValueError("fresh or existing output directory required")
        elif a.verify_stable_sha256 and a.verify_observations_sha256:
            result=capacity.verify(a.output_dir,a.verify_stable_sha256,a.verify_observations_sha256)
        elif a.verify_stable_sha256 is None and a.verify_observations_sha256 is None:
            result=capacity.create(a.output_dir)
        else:
            raise ValueError("both independent pins required")
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Capacity profile refused: check fixed limits, exact native evidence, output and observation pins.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
