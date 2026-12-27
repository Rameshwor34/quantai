"""Review exact public CPI archive headline facts across consecutive documents."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import bls_archive_vintage_crosswalk as review  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive-2024",type=Path,required=True)
    p.add_argument("--archive-2025",type=Path,required=True)
    p.add_argument("--prior-statements",type=Path,required=True)
    a=p.parse_args()
    try:
        blobs=[native.read_local(path,limit=64*1024) for path in (a.archive_2024,a.archive_2025,a.prior_statements)]
        sys.stdout.buffer.write(native.canonical_json(review.audit(*blobs))+b"\n")
        return 0
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print(json.dumps({"status":"blocked","reason":"invalid pinned public archive crosswalk evidence"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
