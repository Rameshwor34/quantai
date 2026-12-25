"""Read-only local full-graph structural and distribution-shift audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.btcx.structural_drift import audit_local_dataset  # noqa: E402
from quantai.config import DATA_DIR  # noqa: E402


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset",choices=("synthetic","elliptic","both"),default="both")
    args=ap.parse_args()
    datasets=("synthetic","elliptic") if args.dataset=="both" else (args.dataset,)
    output={name:audit_local_dataset(DATA_DIR,name) for name in datasets}
    print(json.dumps(output,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
