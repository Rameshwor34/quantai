"""Run or verify the fixed generated-only local return buyer journey."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.research import generated_return_journey as journey  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verify-completion-sha256")
    a = parser.parse_args()
    try:
        result = (journey.verify(a.output_dir, a.verify_completion_sha256)
                  if a.verify_completion_sha256 else journey.create(a.output_dir))
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Generated journey refused: check fresh output or independent pin and exact generated inventory.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
