"""Local exact generated-only REIT income and rate association review."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.research.reit_rate_sensitivity import evaluate


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    a = p.parse_args()
    try:
        if not a.input.is_file() or a.input.is_symlink() or a.input.stat().st_size > 2_000_000:
            raise ValueError("bounded local nonsymlink fixture required")
        print(json.dumps(evaluate(a.input.read_bytes()), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, KeyError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
