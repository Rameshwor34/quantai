"""Generated ambiguous label-linkage witness; no actual identity records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    from quantai.btcx.linkage_uncertainty import run_generated_campaign
    print(json.dumps(run_generated_campaign(),indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
