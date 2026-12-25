"""Print the pinned synthetic forecast family inference report as strict JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root",type=Path,default=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns")
    args=parser.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.portfolio.risk_family import risk_family_report
    print(json.dumps(risk_family_report(args.panel_root),indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
