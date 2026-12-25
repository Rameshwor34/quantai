"""Audit external aggregate JSON or run a generated bounded classification witness."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.btcx.aggregate_feasibility import audit_aggregate, exhaustive_rank_witness  # noqa: E402
from quantai.btcx.calibration_receipt import support_from_arrays  # noqa: E402
from quantai.btcx.data import BtcxGraph  # noqa: E402
from quantai.btcx.protocol import evaluate_test_predictions  # noqa: E402


def synthetic_aggregate():
    y=np.array([1,0,1,0,1,0,1,0,1,0,1,0,0,0,1,0])
    t=np.repeat([35,36,43,44],4)
    p=np.array([.8,.8,.1,.2,.1,.9,.2,.7,.5,.5,.9,.1,.8,.1,.2,.8])
    g=BtcxGraph(np.arange(len(y)),t,np.zeros((len(y),1)),y,np.empty((0,2),dtype=int),name="generated-fixture")
    return evaluate_test_predictions(g,np.arange(len(y)),p),support_from_arrays(y,t)


def read_strict(path):
    blob=Path(path).read_bytes()
    if not 0<len(blob)<=4*1024*1024:
        raise ValueError("aggregate input exceeds resource bound")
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
    if not isinstance(obj,dict) or set(obj)!={"threshold","support","record"}:
        raise ValueError("aggregate input requires threshold, support, record")
    return obj,hashlib.sha256(blob).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,help="externally supplied aggregate record, not a holdout checkpoint")
    args=ap.parse_args()
    if args.input:
        obj,digest=read_strict(args.input)
        r=audit_aggregate(**obj)
        r["input_sha256"]=digest
    else:
        record,support=synthetic_aggregate()
        r={"generated_aggregate_receipt":audit_aggregate(record,support),
           "exhaustive_rank_witness":exhaustive_rank_witness()}
    print(json.dumps(r,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
