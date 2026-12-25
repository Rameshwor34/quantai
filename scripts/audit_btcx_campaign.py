"""Read-only local synthetic/real bounded AML policy campaign; aggregate stdout JSON."""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset",choices=["synthetic","elliptic","both"],default="both")
    ap.add_argument("--max-nodes-per-step",type=int,default=100)
    ap.add_argument("--budget",type=int,default=10)
    args=ap.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.btcx.data import load_btcx
    from quantai.btcx.policy_campaign import run_policy_campaign
    from quantai.config import DATA_DIR
    result={}
    selected=["synthetic","elliptic"] if args.dataset=="both" else [args.dataset]
    for name in selected:
        if name=="elliptic":
            d=DATA_DIR/"raw"/"elliptic"/"parquet"
            if not all((d/f"elliptic_{part}.parquet").is_file() for part in ("nodes","edges")):
                result[name]={"status":"unavailable","reason":"Existing local parquet required; no download or conversion."}
                continue
        g=load_btcx(name)
        result[name]=run_policy_campaign(g,max_nodes_per_step=args.max_nodes_per_step,budget=args.budget)
        del g
        gc.collect()
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
