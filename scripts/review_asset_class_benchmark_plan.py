"""Review a fixed prospective asset-class benchmark plan; no return calculation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import asset_class_benchmark_plan as benchmark  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=native.read_local(a.plan,limit=benchmark.MAX_PLAN)
        result=benchmark.review(raw,a.plan_sha256)
        sys.stdout.buffer.write(native.canonical_json(result)+b"\n")
        return 0 if result["status"]=="declared_ready_for_independent_benchmark_review_only" else 2
    except (ValueError,OSError,TypeError,KeyError):
        print(json.dumps({"status":"blocked","reason":"invalid exact benchmark plan or file operation"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
