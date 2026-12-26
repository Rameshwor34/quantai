"""Build or verify a private founder onboarding dossier from existing exact trial evidence."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import return_trial_onboarding_dossier as dossier  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("repo","archive","extraction","support-dir","rights-checklist","rights-dir","output-dir"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("revision","archive-sha256","completion-sha256","support-sha256","rights-checklist-sha256","rights-proof-sha256"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--support-private-proof",action="store_true")
    p.add_argument("--private-proof",action="store_true")
    p.add_argument("--verify-onboarding-sha256")
    a=p.parse_args()
    e=dossier.Evidence(a.repo,a.revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,
                       a.support_dir,a.support_sha256,a.rights_checklist,a.rights_checklist_sha256,
                       a.rights_dir,a.rights_proof_sha256,a.support_private_proof)
    try:
        result=(dossier.verify(e,a.output_dir,a.verify_onboarding_sha256,a.private_proof)
                if a.verify_onboarding_sha256 else dossier.create(e,a.output_dir,a.private_proof))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Onboarding dossier refused: check exact trial, support and same-revision rights evidence.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
