"""Audit fixed hypothetical MineAI uncertainty bounds; no market or mining activity."""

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
        raise ValueError("invalid scenario JSON or resource bound")
    blob=p.read_bytes()
    if not 0<len(blob)<=1024*1024:
        raise ValueError("scenario JSON exceeds size bound")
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
    if not isinstance(obj,dict) or set(obj)!={"market_box","hardware_box","tariff","joint_scenarios","paired"}:
        raise ValueError("input requires market_box, hardware_box, tariff, joint_scenarios and paired")
    return obj,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="fixed hypothetical scenario JSON; default generated witness")
    args=ap.parse_args()
    from quantai.mine.breakeven_identification import (
        break_even_box,
        compare_correlated_scenarios,
        daily_box,
        paired_rig_box,
        synthetic_witness,
    )

    if args.input:
        obj,digest=read_input(args.input)
        report={"input_sha256":digest,
                "daily":daily_box(obj["market_box"],obj["hardware_box"],tariff=obj["tariff"]),
                "break_even":break_even_box(obj["market_box"],obj["hardware_box"])}
        if obj["joint_scenarios"] is not None:
            report["correlated"]=compare_correlated_scenarios(obj["joint_scenarios"],tariff=obj["tariff"])
        paired=obj["paired"]
        if paired is not None:
            if not isinstance(paired,dict) or set(paired)!={"common_box","rig_a","rig_b"}:
                raise ValueError("paired scenario requires common_box, rig_a and rig_b")
            report["paired_rig"]=paired_rig_box(obj["market_box"],**paired)
    else:
        report=synthetic_witness()
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
