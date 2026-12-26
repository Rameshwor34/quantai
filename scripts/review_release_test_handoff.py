"""Review exact committed source package and independently pinned prior full-ci test chain."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.release_test_handoff import ROLES, persist, review, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    p.add_argument("--revision",required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--inventory-sha256",required=True)
    p.add_argument("--evidence-dir",type=Path,required=True)
    p.add_argument("--platform",required=True)
    for role in ROLES:
        p.add_argument("--"+role.replace("_","-")+"-sha256",required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--write-review",type=Path)
    mode.add_argument("--verify-review",type=Path)
    p.add_argument("--review-sha256")
    args=p.parse_args()
    try:
        pins={r:getattr(args,r+"_sha256") for r in ROLES}
        common=(args.repo,args.revision,args.archive,args.archive_sha256,args.inventory_sha256,
                args.evidence_dir,pins,args.platform)
        if bool(args.verify_review)!=bool(args.review_sha256):
            raise ValueError("independently pinned review required")
        if args.verify_review:
            print(json.dumps(verify(*common,args.verify_review,args.review_sha256),sort_keys=True))
        else:
            raw=review(*common)
            if args.write_review:
                persist(args.write_review,raw)
            sys.stdout.buffer.write(raw)
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError,ParseError,subprocess.SubprocessError):
        print("Source/test-chain handoff refused: check exact tested revision, package, checker and all evidence pins. Full release validation is still required.",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
