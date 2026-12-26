"""Review an independently pinned local historical release evidence ledger."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.release_evidence_ledger import build, persist, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    p.add_argument("--base",type=Path,required=True)
    p.add_argument("--recipe",type=Path,required=True)
    p.add_argument("--recipe-sha256",required=True)
    p.add_argument("--predecessor",type=Path)
    p.add_argument("--predecessor-sha256")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--write",type=Path)
    mode.add_argument("--verify",type=Path)
    p.add_argument("--receipt-sha256")
    args=p.parse_args()
    try:
        common=(args.repo,args.base,args.recipe,args.recipe_sha256)
        opts={"predecessor":args.predecessor,"predecessor_pin":args.predecessor_sha256}
        if bool(args.verify)!=bool(args.receipt_sha256):
            raise ValueError("independent receipt pin required")
        if args.verify:
            print(json.dumps(verify(*common,args.verify,args.receipt_sha256,**opts),sort_keys=True))
        else:
            raw=build(*common,**opts)
            if args.write:
                persist(args.write,raw)
            sys.stdout.buffer.write(raw)
    except (ValueError,OSError,KeyError,TypeError,OverflowError,RecursionError,ParseError,subprocess.SubprocessError):
        print("Historical ledger refused; verify independent pins, exact prior evidence, linear ancestry and prefix.",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
