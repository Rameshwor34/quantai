"""Audit aggregate paired threshold overlap counts or generated bounded witness."""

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
        raise ValueError("invalid aggregate JSON or resource bound")
    blob=p.read_bytes()
    if not 0<len(blob)<=1024*1024:
        raise ValueError("aggregate JSON exceeds size bound")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k]=v
        return result
    def invalid(x):
        raise ValueError(f"non-finite JSON constant {x}")
    obj=json.loads(blob,object_pairs_hook=unique,parse_constant=invalid)
    if not isinstance(obj,dict) or set(obj)!={"strata","positive_count_range","nesting"}:
        raise ValueError("input requires aggregate strata, positive_count_range and nesting")
    return obj,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="external aggregate overlap JSON, never raw transaction rows")
    args=ap.parse_args()
    from quantai.btcx.paired_threshold_bounds import exhaustive_synthetic_witness, paired_policy_bounds

    if args.input:
        obj,digest=read_input(args.input)
        report=paired_policy_bounds(**obj)
        report["input_sha256"]=digest
    else:
        report=exhaustive_synthetic_witness()
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
