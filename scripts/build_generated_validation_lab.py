"""Build or verify the private generated-only validation failure learning lab."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import generated_validation_lab as lab  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("repo","archive","extraction","support-dir","output-dir"):
        p.add_argument("--"+name,required=True,type=Path)
    for name in ("revision","archive-sha256","completion-sha256","support-sha256"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--verify-lab-sha256")
    a=p.parse_args()
    args=(a.repo,a.revision,a.archive,a.archive_sha256,a.extraction,a.completion_sha256,
          a.support_dir,a.support_sha256,a.output_dir)
    try:
        result=(lab.verify(*args,a.verify_lab_sha256) if a.verify_lab_sha256 else lab.create(*args))
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError):
        print("Generated validation lab refused: check original exact local evidence and expected control outcomes.",
              file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
