"""Run a bounded generated scope comparison from local exact reviewed public OpenStatz source."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import openstatz_comparison as comparison  # noqa: E402


def no_network(event, args):
    if event.startswith("socket."):
        raise PermissionError("comparison network activity forbidden")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--public-source-dir",required=True,type=Path)
    p.add_argument("--journey-dir",required=True,type=Path)
    p.add_argument("--journey-sha256",required=True)
    p.add_argument("--output-dir",required=True,type=Path)
    p.add_argument("--verify-comparison-sha256")
    a=p.parse_args()
    sys.addaudithook(no_network)
    args=(a.public_source_dir,a.journey_dir,a.journey_sha256,a.output_dir)
    try:
        result=(comparison.verify(*args,a.verify_comparison_sha256)
                if a.verify_comparison_sha256 else comparison.create(*args))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,ImportError):
        print("Comparison refused: check exact reviewed local source, generated journey, installed arithmetic dependencies and fresh destination.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
