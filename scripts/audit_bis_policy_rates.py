"""Read-only aggregate audit of the pinned BIS policy-rate wide CSV ZIP."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.data.bis_policy_rate import audit_bis_policy_rates  # noqa: E402


def main()->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,required=True)
    args=parser.parse_args()
    try:
        print(json.dumps(audit_bis_policy_rates(args.source_dir),sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,csv.Error,zipfile.BadZipFile)as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
