"""Complete-only independently verified BTC-X family sensitivity audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.family_sensitivity import audit_complete_family  # noqa: E402


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkpoint",required=True)
    ap.add_argument("--frozen-repo",required=True)
    ap.add_argument("--data-dir",required=True)
    ap.add_argument("--final-json")
    ap.add_argument("--historical-json")
    args=ap.parse_args()
    result=audit_complete_family(args.checkpoint,frozen_repo=args.frozen_repo,data_dir=args.data_dir,
                                 final_json=args.final_json,historical_json=args.historical_json)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
