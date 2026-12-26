"""Inspect exact historical wheel distribution metadata and source rights boundaries."""
import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.wheel_rights_boundary import persist, review, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    p.add_argument("--revision",required=True)
    p.add_argument("--wheel",type=Path,required=True)
    p.add_argument("--wheel-sha256",required=True)
    p.add_argument("--package-receipt",type=Path,required=True)
    p.add_argument("--package-receipt-sha256",required=True)
    p.add_argument("--candidate-revision")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--write",type=Path)
    mode.add_argument("--verify",type=Path)
    p.add_argument("--receipt-sha256")
    a=p.parse_args()
    try:
        args=(a.repo,a.revision,a.wheel,a.wheel_sha256,a.package_receipt,a.package_receipt_sha256)
        opts={"candidate_revision":a.candidate_revision}
        if bool(a.verify)!=bool(a.receipt_sha256):
            raise ValueError("independent receipt pin required")
        if a.verify:
            print(json.dumps(verify(*args,a.verify,a.receipt_sha256,**opts),sort_keys=True))
        else:
            raw=review(*args,**opts)
            if a.write:
                persist(a.write,raw)
            sys.stdout.buffer.write(raw)
    except (ValueError,OSError,KeyError,TypeError,OverflowError,RecursionError,subprocess.SubprocessError,zipfile.BadZipFile):
        print("Wheel rights review refused; verify exact historical artifact/source pins and supported metadata.",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
