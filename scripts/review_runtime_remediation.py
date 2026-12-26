"""No-install local review of exact dependency drift and retained historical advisory records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import runtime_remediation_review as review  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","scope-file","bom","capture","details","report-dir","candidate-capture","output-dir"):
        p.add_argument("--"+n,required=True,type=Path)
    for n in ("revision","scope-sha256","bom-sha256","capture-sha256","details-sha256","report-sha256","candidate-capture-sha256"):
        p.add_argument("--"+n,required=True)
    p.add_argument("--verify-remediation-sha256")
    a=p.parse_args()
    h=review.Historical(a.scope_file,a.scope_sha256,a.bom,a.bom_sha256,a.capture,a.capture_sha256,
                        a.details,a.details_sha256,a.report_dir,a.report_sha256,a.candidate_capture,a.candidate_capture_sha256)
    args=(a.repo,a.revision,h,a.output_dir)
    try:
        result=(review.verify(*args,a.verify_remediation_sha256) if a.verify_remediation_sha256 else review.create(*args))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Remediation review refused: check exact local source and historical captured evidence pins.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
