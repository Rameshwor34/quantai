"""Reconcile explicitly allowlisted test skips without exporting raw JUnit or test names."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.test_skip_policy import PLATFORMS, admit_skips  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("validation", "selection", "unit-junit", "leakage-junit", "out"):
        p.add_argument("--" + flag, type=Path, required=True)
    p.add_argument("--expected-validation-sha256", required=True)
    p.add_argument("--expected-selection-sha256", required=True)
    p.add_argument("--platform", required=True, choices=sorted(PLATFORMS))
    a = p.parse_args()
    value = admit_skips(a.validation, a.selection, a.unit_junit, a.leakage_junit,
                        platform=a.platform, expected_validation_sha256=a.expected_validation_sha256,
                        expected_selection_sha256=a.expected_selection_sha256)
    with a.out.open("xb") as f:
        f.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n")
    print(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
