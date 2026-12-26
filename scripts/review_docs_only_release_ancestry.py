"""Verify strictly linear docs-only ancestry while preserving prior tested scope."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.docs_only_release_ancestry import persist, review, verify  # noqa: E402
from quantai.research.release_test_handoff import ROLES  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    for side in ("tested","candidate"):
        p.add_argument("--"+side+"-revision",required=True)
        p.add_argument("--"+side+"-archive",type=Path,required=True)
        p.add_argument("--"+side+"-archive-sha256",required=True)
        p.add_argument("--"+side+"-inventory-sha256",required=True)
    p.add_argument("--evidence-dir",type=Path,required=True)
    p.add_argument("--platform",required=True)
    p.add_argument("--prior-handoff",type=Path,required=True)
    p.add_argument("--prior-handoff-sha256",required=True)
    for role in ROLES:
        p.add_argument("--"+role.replace("_","-")+"-sha256",required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--write-review",type=Path)
    mode.add_argument("--verify-review",type=Path)
    p.add_argument("--review-sha256")
    args=p.parse_args()
    try:
        pins={r:getattr(args,r+"_sha256") for r in ROLES}
        common=(args.repo,args.tested_revision,args.tested_archive,args.tested_archive_sha256,args.tested_inventory_sha256,
                args.candidate_revision,args.candidate_archive,args.candidate_archive_sha256,args.candidate_inventory_sha256,
                args.evidence_dir,pins,args.platform,args.prior_handoff,args.prior_handoff_sha256)
        if bool(args.verify_review)!=bool(args.review_sha256):
            raise ValueError("independently pinned review required")
        if args.verify_review:
            print(json.dumps(verify(*common,args.verify_review,args.review_sha256),sort_keys=True))
        else:
            raw=review(*common)
            if args.write_review:
                persist(args.write_review,raw)
            sys.stdout.buffer.write(raw)
    except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError,ParseError,subprocess.SubprocessError):
        print("Docs-only ancestry refused: check exact packages, linear permitted ancestry and prior test-chain pins. Candidate tests remain unestablished.",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
