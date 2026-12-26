"""Build a private browser index for exact generated pilot output, no server."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from quantai.research import pilot_demo_navigation as m  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='operation',required=True)
    for name in ('build','verify'):
        q=sub.add_parser(name)
        q.add_argument('--archive',required=True,type=Path)
        q.add_argument('--archive-sha256',required=True)
        q.add_argument('--launch-sha256',required=True)
        q.add_argument('--output',required=True,type=Path)
        if name=='build':
            q.add_argument('--repo',required=True,type=Path)
            q.add_argument('--revision',required=True)
            q.add_argument('--request',required=True,type=Path)
            q.add_argument('--request-sha256',required=True)
            q.add_argument('--scope-dir',required=True,type=Path)
            q.add_argument('--scope-sha256',required=True)
            q.add_argument('--lane',required=True,action='append')
        else:
            q.add_argument('--index-sha256',required=True)
    a=p.parse_args()
    args=(a.archive,a.archive_sha256,a.launch_sha256,a.output)
    try:
        if a.operation=='build':
            result=m.build(a.repo,a.revision,a.request,a.request_sha256,a.scope_dir,a.scope_sha256,tuple(a.lane),*args)
        else:
            result=m.verify(*args,a.index_sha256)
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
        p.exit(2,'Local pilot navigation refused. Check independent pins, native scope and fresh output.\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
