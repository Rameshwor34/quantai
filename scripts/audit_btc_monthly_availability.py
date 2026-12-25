"""Read-only BTC monthly aggregate and EOD completion availability audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.data.btc_monthly_availability import audit_btc_monthly  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily",type=Path,required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--monthly",type=Path,required=True)
    args=parser.parse_args()
    try:
        print(json.dumps(audit_btc_monthly(args.daily,args.archive,args.monthly),sort_keys=True,indent=2,allow_nan=False))
    except (ValueError,FileNotFoundError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2
    return 0


if __name__=="__main__":
    main()
