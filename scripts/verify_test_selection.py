"""Reconcile exact collected test identities against aggregate validation and JUnit."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.test_selection import reconcile_selection  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--validation",type=Path,required=True)
    p.add_argument("--expected-validation-sha256",required=True)
    p.add_argument("--unit-selection",type=Path,required=True)
    p.add_argument("--leakage-selection",type=Path,required=True)
    p.add_argument("--unit-junit",type=Path,required=True)
    p.add_argument("--leakage-junit",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=reconcile_selection(a.validation,a.unit_selection,a.leakage_selection,a.unit_junit,a.leakage_junit,
                               expected_validation_sha256=a.expected_validation_sha256)
    with a.out.open("xb") as f:
        f.write(json.dumps(result,indent=2,sort_keys=True,allow_nan=False).encode()+b"\n")
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
