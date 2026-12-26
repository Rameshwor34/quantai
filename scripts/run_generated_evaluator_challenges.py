"""Run or independently verify the local generated product acceptance challenges."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.research import generated_evaluator_challenges as challenges  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--journey-dir",required=True,type=Path)
    p.add_argument("--journey-sha256",required=True)
    p.add_argument("--overview",required=True,type=Path)
    p.add_argument("--overview-sha256",required=True)
    p.add_argument("--output-dir",required=True,type=Path)
    p.add_argument("--private-proof",action="store_true")
    p.add_argument("--verify-result-sha256")
    a=p.parse_args()
    args=(a.journey_dir,a.journey_sha256,a.overview,a.overview_sha256,a.output_dir)
    try:
        result=(challenges.verify(*args,a.verify_result_sha256,a.private_proof)
                if a.verify_result_sha256 else challenges.create(*args,a.private_proof))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Generated evaluator challenges refused: check original pins, exact control outcomes and destination.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
