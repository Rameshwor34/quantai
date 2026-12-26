"""Prepare, verify or record a local reviewer handoff form with generated baseline only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import reviewer_handoff_record as record  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=("prepare","verify-template","record","verify-record"))
    for name in ("repo","archive","extraction","support-dir","template-dir"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("revision","archive-sha256","completion-sha256","support-sha256"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--template-proof-sha256")
    p.add_argument("--record-file",type=Path)
    p.add_argument("--record-sha256")
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--verify-record-sha256")
    a=p.parse_args()
    b=record.Basis(a.repo,a.revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,a.support_dir,a.support_sha256)
    try:
        if a.operation=="prepare":
            if any(x is not None for x in (a.template_proof_sha256,a.record_file,a.record_sha256,a.output_dir,a.verify_record_sha256)):
                raise ValueError("template destination only")
            result=record.prepare(b,a.template_dir)
        elif a.operation=="verify-template":
            if not a.template_proof_sha256 or any(x is not None for x in (a.record_file,a.record_sha256,a.output_dir,a.verify_record_sha256)):
                raise ValueError("template proof only")
            result=record.verify_template(b,a.template_dir,a.template_proof_sha256)
        else:
            if not all((a.template_proof_sha256,a.record_file,a.record_sha256,a.output_dir)):
                raise ValueError("local copied record and source proof required")
            args=(b,a.template_dir,a.template_proof_sha256,a.record_file,a.record_sha256,a.output_dir)
            if a.operation=="verify-record" and a.verify_record_sha256:
                result=record.verify_record(*args,a.verify_record_sha256)
            elif a.operation=="record" and a.verify_record_sha256 is None:
                result=record.create_record(*args)
            else:
                raise ValueError("exact record verification pin required")
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Reviewer handoff refused: check exact generated baseline, input pins and strict copied form.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
