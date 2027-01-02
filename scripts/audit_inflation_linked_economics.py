"""Local stipulated inflation-linked holding and purchasing-power review."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.multicurrency.model import sha, strict_json  # noqa: E402
from quantai.research.inflation_linked_economics import linker_report  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if (
            not args.input.is_file()
            or args.input.is_symlink()
            or not 0 < args.input.stat().st_size <= 1024**2
        ):
            raise ValueError("bounded ordinary local scenario file required")
        data = strict_json(args.input.read_bytes())
        print(json.dumps({"input_sha256": sha(data), **linker_report(data)}, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
