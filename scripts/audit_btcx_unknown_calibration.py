"""Audit explicit aggregate unknown-score bins, or run generated toy witness."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.btcx.unknown_calibration_bounds import (  # noqa: E402
    exhaustive_synthetic_witness,
    population_calibration_bounds,
    prior_odds_mean_envelope,
)


def read_input(path):
    path=Path(path)
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=1024*1024:
        raise ValueError("invalid aggregate JSON or size bound")
    blob=path.read_bytes()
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
    data=json.loads(blob,object_pairs_hook=unique,parse_constant=invalid)
    if not isinstance(data,dict) or set(data)!={"bins","positive_count_range","prior_shift"}:
        raise ValueError("input requires explicit unknown-score bins, positive_count_range and prior_shift")
    return data,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="explicit aggregate unknown-score JSON; not known-only checkpoints")
    args=ap.parse_args()
    if args.input is None:
        report=exhaustive_synthetic_witness()
    else:
        obj,digest=read_input(args.input)
        report={"input_sha256":digest,"population":population_calibration_bounds(
            obj["bins"],positive_count_range=obj["positive_count_range"])}
        shift=obj["prior_shift"]
        if shift is not None:
            if not isinstance(shift,dict) or set(shift)!={"source_prior","target_prior"}:
                raise ValueError("prior_shift requires source_prior and target_prior")
            report["conditional_prior_shift"]=prior_odds_mean_envelope(obj["bins"],**shift)
        else:
            report["conditional_prior_shift"]=None
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
