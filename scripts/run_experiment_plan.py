"""Execute or independently verify fixed local synthetic experiment plans."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.experiment_plan import PROFILES, run_experiment, verify_experiment  # noqa: E402


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    run=subs.add_parser("run")
    run.add_argument("--directory",type=Path,required=True)
    run.add_argument("--profiles",nargs="+",choices=tuple(PROFILES),required=True)
    run.add_argument("--skip",nargs="*",choices=tuple(PROFILES),default=[])
    run.add_argument("--max-new-units",type=int,default=3)
    verify=subs.add_parser("verify")
    verify.add_argument("--directory",type=Path,required=True)
    verify.add_argument("--expected-plan-sha256")
    a=parser.parse_args()
    result=(run_experiment(a.directory,tuple(a.profiles),skip=tuple(a.skip),max_new_units=a.max_new_units)
            if a.command=="run" else verify_experiment(a.directory,expected_plan_sha256=a.expected_plan_sha256))
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
