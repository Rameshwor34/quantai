"""Resume the complete fixed registered BTC-X experiment, aggregate checkpoint only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.data import load_btcx  # noqa: E402
from quantai.btcx.registered_resume import file_identity, run_registered_resume  # noqa: E402
from quantai.config import DATA_DIR  # noqa: E402


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",choices=("synthetic","elliptic"),default="elliptic")
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--max-pairs",type=int,default=None)
    args=parser.parse_args()
    d=DATA_DIR/("raw/elliptic/parquet" if args.data=="elliptic" else "processed/elliptic_synthetic")
    files=[d/"elliptic_nodes.parquet",d/"elliptic_edges.parquet"]
    if not all(p.is_file() for p in files):
        parser.error("existing parquet files required; no download/conversion")
    inputs=[file_identity(p) for p in files]
    graph=load_btcx(args.data)
    if inputs!=[file_identity(p) for p in files]:
        parser.error("input files changed while loading graph")
    report=run_registered_resume(graph,checkpoint=args.checkpoint,input_files=inputs,
                                 max_pairs=args.max_pairs,progress=True)
    print(json.dumps(report,indent=1,allow_nan=False))


if __name__=="__main__":
    main()
