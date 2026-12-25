"""Audit exact CLI help parity and dependency-free startup with historical source."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.cli_startup import audit_startup  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats", type=int, choices=(1, 2, 3), default=2)
    a = p.parse_args()
    print(json.dumps(audit_startup(ROOT, repeats=a.repeats), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
