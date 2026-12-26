"""Build, verify, extract or execute exact local generated-only return trial package."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import current_return_trial_bundle as bundle  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=("build","verify","extract","rehearse"))
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--revision",required=True)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--archive-sha256")
    p.add_argument("--directory",type=Path)
    a=p.parse_args()
    args=(a.repo,a.revision,a.archive)
    try:
        if a.operation=="build":
            if a.archive_sha256 or a.directory:
                raise ValueError("build destination only")
            result=bundle.build(*args)
        elif a.operation=="verify":
            if not a.archive_sha256 or a.directory:
                raise ValueError("archive pin required")
            result=bundle.verify(*args,a.archive_sha256)
        else:
            if not a.archive_sha256 or not a.directory:
                raise ValueError("archive pin and fresh directory required")
            result=getattr(bundle,a.operation)(*args,a.archive_sha256,a.directory)
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Current generated trial bundle refused: check committed source, archive pin, exact inventory and fresh destination.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
