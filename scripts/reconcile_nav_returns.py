"""Reconcile dated local valuations and report TWR and money-weighted return."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.backtest.cashflow_performance import reconcile_cashflow_performance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="private local JSON, never commit inputs or report")
    args = parser.parse_args()
    if not args.input.is_file() or args.input.stat().st_size > 20*1024**2:
        parser.error("input must be a local file of at most 20 MiB")
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON field {key}")
            result[key] = value
        return result
    try:
        p = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        print(json.dumps(reconcile_cashflow_performance(p), indent=2, allow_nan=False))
    except (TypeError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
