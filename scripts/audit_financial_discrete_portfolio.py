"""Private bounded exact-lot portfolio/cost frontier."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.portfolio.discrete_lot_frontier import audit_discrete_portfolio


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args(argv)
    if not args.input.is_file() or args.input.stat().st_size > 2 * 1024**2:
        parser.error("bounded local file of at most 2 MiB required")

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
        data = json.loads(
            args.input.read_text(encoding="utf-8"),
            object_pairs_hook=unique,
            parse_constant=reject,
        )
        encoded = json.dumps(audit_discrete_portfolio(data), indent=2, allow_nan=False)
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as exc:
        parser.error(str(exc))
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
