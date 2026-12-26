"""Create or replay private generated-review engineering triage from exact existing receipts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import generated_review_triage as triage  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=("plan","verify-plan","replay","verify-replay"))
    for n in ("repo","archive","extraction","support-dir","template-dir","record-file","handoff-dir","lab-dir","plan-dir"):
        p.add_argument("--"+n,required=True,type=Path)
    for n in ("revision","archive-sha256","completion-sha256","support-sha256","template-proof-sha256",
              "record-sha256","handoff-proof-sha256","lab-sha256"):
        p.add_argument("--"+n,required=True)
    p.add_argument("--plan-proof-sha256")
    p.add_argument("--issue")
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--verify-reproduction-sha256")
    a=p.parse_args()
    b=triage.handoff.Basis(a.repo,a.revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,a.support_dir,a.support_sha256)
    e=triage.Evidence(b,a.template_dir,a.template_proof_sha256,a.record_file,a.record_sha256,a.handoff_dir,
                      a.handoff_proof_sha256,a.lab_dir,a.lab_sha256)
    try:
        if a.operation=="plan":
            if any(x is not None for x in (a.plan_proof_sha256,a.issue,a.output_dir,a.verify_reproduction_sha256)):
                raise ValueError("fresh plan only")
            result=triage.create(e,a.plan_dir)
        elif a.operation=="verify-plan":
            if not a.plan_proof_sha256 or any(x is not None for x in (a.issue,a.output_dir,a.verify_reproduction_sha256)):
                raise ValueError("plan proof only")
            result=triage.verify(e,a.plan_dir,a.plan_proof_sha256)
        else:
            if not all((a.plan_proof_sha256,a.issue,a.output_dir)):
                raise ValueError("plan proof, issue and output required")
            args=(e,a.plan_dir,a.plan_proof_sha256,a.issue,a.output_dir)
            if a.operation=="verify-replay" and a.verify_reproduction_sha256:
                result=triage.verify_replay(*args,a.verify_reproduction_sha256)
            elif a.operation=="replay" and a.verify_reproduction_sha256 is None:
                result=triage.replay(*args)
            else:
                raise ValueError("reproduction proof required")
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Generated review triage refused: check independently pinned local generated evidence and unresolved criterion.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
