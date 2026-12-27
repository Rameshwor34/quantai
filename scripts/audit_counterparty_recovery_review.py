"""Generated-only counterparty recovery, netting and cash timing receipt."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.portfolio.counterparty_recovery_review import evaluate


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
