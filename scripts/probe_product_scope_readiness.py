"""Observe or independently recheck local generated product scope and optional runtime readiness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import product_scope_readiness as readiness  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","archive","extraction","support-dir","static-root","output-dir"):
        p.add_argument("--"+n,required=True,type=Path)
    for n in ("revision","archive-revision","archive-sha256","completion-sha256","support-sha256"):
        p.add_argument("--"+n,required=True)
    p.add_argument("--verify-readiness-sha256")
    a=p.parse_args()
    core=readiness.Core(a.archive_revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,
                        a.support_dir,a.support_sha256)
    args=(a.repo,a.revision,core,a.static_root,a.output_dir)
    try:
        result=(readiness.verify(*args,a.verify_readiness_sha256)
                if a.verify_readiness_sha256 else readiness.create(*args))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,ImportError):
        print("Local readiness refused: check exact committed declarations and generated core evidence.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
