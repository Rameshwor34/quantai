"""Print bounded synthetic adaptive-selection optimism study."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.validate.selection_optimism import run_selection_optimism, verify_selection_receipt  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    report=run_selection_optimism()
    if not verify_selection_receipt(report):
        raise ValueError("selection audit receipt invalid")
    print(json.dumps(report,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
