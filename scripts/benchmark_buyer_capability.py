"""Run or verify a bounded local generated buyer kit capability benchmark."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import buyer_capability_benchmark as bench  # noqa: E402


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("run","verify"):
        cmd=sub.add_parser(name)
        for field in ("archive","repo","directory"):
            cmd.add_argument("--"+field,type=Path,required=True)
        cmd.add_argument("--archive-sha256",required=True)
        cmd.add_argument("--revision",required=True)
        if name=="run":
            cmd.add_argument("--repetitions",type=int,default=3)
            cmd.add_argument("--parent-cpu",action="store_true")
        else:
            cmd.add_argument("--expected-capability-sha256",required=True)
    a=parser.parse_args()
    args=(a.archive,a.archive_sha256,a.repo,a.revision,a.directory)
    try:
        result=(bench.run(*args,a.repetitions,parent_cpu=a.parent_cpu) if a.command=="run" else
                bench.verify(*args,a.expected_capability_sha256))
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,RecursionError,RuntimeError,
            subprocess.SubprocessError,zipfile.BadZipFile):
        print('{"error":"buyer_capability_benchmark_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
