"""Local fictional lifecycle NPV, book/cash and reward settlement scenario."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.mine.lifecycle_economics import lifecycle_report
from quantai.multicurrency.model import sha, strict_json


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if (
            not args.input.is_file()
            or args.input.is_symlink()
            or not 0 < args.input.stat().st_size <= 4 * 1024**2
        ):
            raise ValueError("bounded ordinary local scenario file required")
        payload = strict_json(args.input.read_bytes())
        print(
            json.dumps({"input_sha256": sha(payload), **lifecycle_report(payload)}, indent=2, allow_nan=False)
        )
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
