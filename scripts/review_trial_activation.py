"""Create or verify an offline local trial activation plan from explicitly pinned local evidence."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import trial_activation as activation  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("create","verify"))
    p.add_argument("--directory",type=Path,required=True)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--expected-private-proof-sha256")
    a=p.parse_args()
    try:
        args=(a.repo,a.manifest,a.manifest_sha256)
        if a.command=="create" and a.expected_private_proof_sha256 is None:
            result=activation.create(a.directory,*args)
        elif a.command=="verify" and a.expected_private_proof_sha256 is not None:
            result=activation.verify(a.directory,a.expected_private_proof_sha256,*args)
        else:
            raise ValueError("wrong command pins")
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,RecursionError,subprocess.SubprocessError,zipfile.BadZipFile):
        print('{"error":"trial_activation_rejected"}',file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
