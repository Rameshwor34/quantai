"""Private generated results-only backup, verification and restore."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from quantai.research import pilot_output_handoff as m  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    for name in ('build','verify','restore','verify-restored'):
        q=sub.add_parser(name)
        q.add_argument('--archive',type=Path,required=True)
        q.add_argument('--launch-sha256',required=True)
        if name=='build':
            q.add_argument('--repo',type=Path,required=True)
            q.add_argument('--revision',required=True)
            q.add_argument('--request',type=Path,required=True)
            q.add_argument('--request-sha256',required=True)
            q.add_argument('--scope-dir',type=Path,required=True)
            q.add_argument('--scope-sha256',required=True)
            q.add_argument('--lane',action='append',required=True)
            q.add_argument('--launch-dir',type=Path,required=True)
        else:
            q.add_argument('--archive-sha256',required=True)
        if name in ('restore','verify-restored'):
            q.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    try:
        if a.command=='build':
            result=m.build(a.repo,a.revision,a.request,a.request_sha256,a.scope_dir,a.scope_sha256,tuple(a.lane),a.launch_dir,a.launch_sha256,a.archive)
        else:
            args=(a.archive,a.archive_sha256,a.launch_sha256)
            if a.command=='verify':
                result=m.verify(*args)
            elif a.command=='restore':
                result=m.restore(*args,a.output)
            else:
                result=m.verify_restored(*args,a.output)
    except (ValueError,KeyError,OSError,TypeError,subprocess.SubprocessError):
        p.exit(2,'Private results handoff refused. Check independent pins, exact generated inventory and fresh output.\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
