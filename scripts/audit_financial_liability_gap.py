"""Local declared asset-liability and liquidity schedule audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.research.liability_gap_audit import audit_liability_gap


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args(argv)
    if not args.input.is_file() or args.input.stat().st_size > 2 * 1024**2:
        parser.error("local file of at most 2 MiB required")

    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate field {key}")
            out[key] = value
        return out

    def reject(value):
        raise ValueError(f"non-JSON constant {value}")

    try:
        spec = json.loads(
            args.input.read_text(encoding="utf-8"),
            object_pairs_hook=unique,
            parse_constant=reject,
        )
        report = json.dumps(audit_liability_gap(spec), indent=2, allow_nan=False)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError) as exc:
        parser.error(str(exc))
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
