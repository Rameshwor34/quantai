"""Read-only bounded feature-view audit, aggregate JSON stdout, no download."""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.data import load_btcx  # noqa: E402
from quantai.btcx.feature_provenance import run_feature_provenance, verify_local_layout  # noqa: E402
from quantai.config import DATA_DIR  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",choices=("synthetic","elliptic","both"),default="both")
    parser.add_argument("--cap",type=int,default=100)
    args=parser.parse_args()
    output={}
    for name in ("synthetic","elliptic") if args.dataset=="both" else (args.dataset,):
        layout=None
        if name=="elliptic":
            d=DATA_DIR/"raw"/"elliptic"/"parquet"
            if not all((d/f"elliptic_{part}.parquet").is_file() for part in ("nodes","edges")):
                output[name]={"status":"unavailable","reason":"existing local parquet required; no conversion/download"}
                continue
            layout=verify_local_layout(DATA_DIR)
        g=load_btcx(name)
        output[name]=run_feature_provenance(g,cap=args.cap,layout_witness=layout)
        del g
        gc.collect()
    print(json.dumps(output,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
