"""Private generated pilot interpretation practice; no data entry or scoring."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from quantai.research import pilot_interpretation_exercise as m  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',required=True,type=Path)
    p.add_argument('--archive-sha256',required=True)
    p.add_argument('--launch-sha256',required=True)
    p.add_argument('--navigation',required=True,type=Path)
    p.add_argument('--index-sha256',required=True)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--verify-sha256')
    a=p.parse_args()
    args=(a.archive,a.archive_sha256,a.launch_sha256,a.navigation,a.index_sha256,a.output)
    try:
        result=m.verify(*args,a.verify_sha256) if a.verify_sha256 else m.create(*args)
    except (ValueError,KeyError,TypeError,OSError):
        p.exit(2,'Private interpretation exercise refused. Check exact generated walkthrough and pinned inputs.\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
