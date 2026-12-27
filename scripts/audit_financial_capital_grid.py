"""Local fixed-input capital-grid financial replay."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

# The existing strict caller-facing audit already implements the source,
# chronology, benchmark, FX and cash-funded execution admission contract.
from run_financial_audit import audit

from quantai.backtest.capital_grid_audit import audit_capital_grid


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args(argv)
    if not args.input.is_file() or args.input.stat().st_size > 20 * 1024**2:
        p.error("bounded private local input of at most 20 MiB required")

    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON field {k}")
            out[k] = v
        return out

    def reject(value):
        raise ValueError(f"non-JSON constant {value}")

    try:
        payload = json.loads(
            args.input.read_text(encoding="utf-8"),
            object_pairs_hook=unique,
            parse_constant=reject,
        )
        encoded = json.dumps(
            audit_capital_grid(payload, audit), indent=2, allow_nan=False
        )
    except (ValueError, ArithmeticError, TypeError, KeyError, OSError) as exc:
        p.error(str(exc))
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
