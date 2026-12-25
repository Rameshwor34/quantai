"""Local read-only comparator campaign, stdout aggregate JSON only."""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",choices=("synthetic","elliptic","both"),default="both")
    parser.add_argument("--cap",type=int,default=100)
    args=parser.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.btcx.baseline_comparison import run_baseline_comparison
    from quantai.btcx.data import load_btcx
    from quantai.config import DATA_DIR
    output={}
    for name in ("synthetic","elliptic") if args.dataset=="both" else (args.dataset,):
        if name=="elliptic":
            d=DATA_DIR/"raw"/"elliptic"/"parquet"
            if not all((d/f"elliptic_{part}.parquet").is_file() for part in ("nodes","edges")):
                output[name]={"status":"unavailable","reason":"existing local parquet required; no conversion/download"}
                continue
        g=load_btcx(name)
        output[name]=run_baseline_comparison(g,cap=args.cap)
        del g
        gc.collect()
    print(json.dumps(output,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
