"""Inspect a frozen public CPI proxy plan or score separately recorded outcome."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import bls_prospective_proxy as proxy  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--outcome",type=Path)
    p.add_argument("--outcome-sha256")
    a=p.parse_args()
    try:
        if (a.outcome is None)!=(a.outcome_sha256 is None):
            raise ValueError("separate outcome requires independent exact pin")
        plan=native.read_local(a.plan,limit=64*1024)
        result=proxy.verify_plan(plan)
        if a.outcome is not None:
            raw=native.read_local(a.outcome,limit=64*1024)
            result=proxy.score_outcome(plan,raw,a.outcome_sha256)
        sys.stdout.buffer.write(native.canonical_json(result)+b"\n")
        return 0
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print(json.dumps({"status":"blocked","reason":"invalid frozen plan or separately pinned observed target"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
