"""Print fixed hypothetical MineAI liquidity-runway stress comparisons."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.mine.liquidity_runway import run_liquidity_runway_study  # noqa: E402


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run_liquidity_runway_study(),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
