"""Generated-only counterparty recovery, netting and cash timing receipt."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.portfolio.counterparty_recovery_review import evaluate  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args()
    try:
        if not args.input.is_file() or args.input.is_symlink() or args.input.stat().st_size > 2_000_000:
            raise ValueError("bounded local nonsymlink fixture required")
        print(json.dumps(evaluate(args.input.read_bytes()), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, KeyError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
