"""Diagnose a private current generated return trial without executing retained source."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import return_trial_support as support  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--revision",required=True)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--extraction",required=True,type=Path)
    p.add_argument("--completion-sha256")
    p.add_argument("--output-dir",required=True,type=Path)
    p.add_argument("--private-proof",action="store_true")
    p.add_argument("--verify-support-sha256")
    a=p.parse_args()
    args=(a.repo,a.revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,a.output_dir)
    try:
        result=(support.verify(*args,a.verify_support_sha256,a.private_proof)
                if a.verify_support_sha256 else support.create(*args,a.private_proof))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Support diagnosis refused: check local request pins, trusted archive and fresh support output.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
