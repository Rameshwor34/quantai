"""Hypothetical interval-availability partial-identification audit."""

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
        raise ValueError("invalid hypothetical JSON or size bound")
    blob=p.read_bytes()
    if not 0<len(blob)<=1024*1024:
        raise ValueError("hypothetical input exceeds size bound")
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
    if not isinstance(obj,dict) or set(obj)!={"intervals","group_bounds","total_active_hours","candidate_tariffs"}:
        raise ValueError("input requires intervals, group_bounds, total_active_hours, candidate_tariffs")
    return obj,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="fixed hypothetical scenario JSON; no actual mining activity")
    args=ap.parse_args()
    from quantai.mine.availability_alignment import (
        availability_bounds,
        exhaustive_synthetic_witness,
        shared_tariff_contrast,
    )

    if args.input:
        obj,digest=read_input(args.input)
        report={"input_sha256":digest,"availability":availability_bounds(
            obj["intervals"],obj["group_bounds"],obj["total_active_hours"])}
        candidate=obj["candidate_tariffs"]
        if candidate is not None:
            report["shared_tariff_contrast"]=shared_tariff_contrast(
                obj["intervals"],obj["group_bounds"],obj["total_active_hours"],candidate)
    else:
        report=exhaustive_synthetic_witness()
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
