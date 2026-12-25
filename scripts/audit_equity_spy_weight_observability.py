"""Read-only annual holdings weight observability audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.data.equity_spy_weight_observability import audit_spy_weights  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle",type=Path,required=True)
    parser.add_argument("--source-data-dir",type=Path,required=True)
    parser.add_argument("--holdings",type=Path,required=True)
    args=parser.parse_args()
    try:
        report=audit_spy_weights(args.bundle,args.source_data_dir,args.holdings)
    except (ValueError,FileNotFoundError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    main()
