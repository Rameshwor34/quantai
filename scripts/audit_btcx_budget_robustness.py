"""Generated toy aggregate budget frontier or strict external aggregate scenario."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def read_input(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=1024*1024:
        raise ValueError("invalid aggregate input or size bound")
    blob=p.read_bytes()
    if not 0<len(blob)<=1024*1024:
        raise ValueError("aggregate input exceeds size bound")
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:
                raise ValueError("duplicate JSON key")
            obj[k]=v
        return obj
    def invalid(x):
        raise ValueError(f"non-finite JSON constant {x}")
    obj=json.loads(blob,object_pairs_hook=unique,parse_constant=invalid)
    if not isinstance(obj,dict) or set(obj)!={"steps","budget","positive_count_range","contrast"}:
        raise ValueError("aggregate input requires steps, budget, positive_count_range and contrast")
    return obj,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="explicit aggregate toy score-group scenario, never raw rows")
    args=ap.parse_args()
    from quantai.btcx.aggregate_budget_robustness import (
        budget_frontier,
        compare_allocations,
        exhaustive_synthetic_witness,
    )

    if args.input:
        obj,digest=read_input(args.input)
        result={"input_sha256":digest,"frontier":budget_frontier(obj["steps"],budget=obj["budget"],positive_count_range=obj["positive_count_range"])}
        c=obj["contrast"]
        if c is None:
            result["contrast"]=None
        else:
            if not isinstance(c,dict) or set(c)!={"reference","candidate"}:
                raise ValueError("contrast requires two fixed-budget allocations")
            result["contrast"]=compare_allocations(obj["steps"],c["reference"],c["candidate"],
                                                   budget=obj["budget"],positive_count_range=obj["positive_count_range"])
    else:
        result=exhaustive_synthetic_witness()
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
