"""Private no-install pilot boundary CLI."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research import pilot_scope_selector as module  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--revision',required=True)
    p.add_argument('--request',type=Path,required=True)
    p.add_argument('--request-sha256',required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--verify-sha256')
    a=p.parse_args()
    args=(a.repo,a.revision,a.request,a.request_sha256,a.output)
    try:
        result=module.verify(*args,a.verify_sha256) if a.verify_sha256 else module.create(*args)
    except (ValueError,OSError,KeyError,subprocess.SubprocessError):
        p.exit(2,'Pilot scope not established. Check exact request and generated evidence.\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
