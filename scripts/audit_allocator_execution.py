"""Print bounded allocator/execution study receipt, without writing results."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.portfolio.allocator_execution import run_allocator_execution_study  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root",type=Path,default=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns")
    args=parser.parse_args()
    print(json.dumps(run_allocator_execution_study(args.panel_root),sort_keys=True,allow_nan=False,indent=2))


if __name__=="__main__":
    main()
