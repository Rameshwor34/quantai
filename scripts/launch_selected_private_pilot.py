"""Launch the explicit admitted generated pilot lanes locally."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from quantai.research import pilot_lane_launcher as m  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--revision',required=True)
    p.add_argument('--request',required=True,type=Path)
    p.add_argument('--request-sha256',required=True)
    p.add_argument('--scope-dir',required=True,type=Path)
    p.add_argument('--scope-sha256',required=True)
    p.add_argument('--lane',required=True,action='append')
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--verify-sha256')
    a=p.parse_args()
    args=(a.repo,a.revision,a.request,a.request_sha256,a.scope_dir,a.scope_sha256,tuple(a.lane),a.output)
    try:
        result=m.verify(*args,a.verify_sha256) if a.verify_sha256 else m.create(*args)
    except (ValueError,KeyError,OSError,subprocess.SubprocessError):
        p.exit(2,'Generated pilot launch refused. Check selected scope, independent pins and fresh output.\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
