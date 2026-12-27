"""Local aggregate-only review of all primary price-jump candidates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from quantai.data.audit import flagged_discrepancy_review
from quantai.data.manifest import sha256_file


def load(path: Path, ticker_column: str, expected: str) -> pd.DataFrame:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1024**3:
        raise ValueError("expected a bounded regular local file")
    if sha256_file(path) != expected:
        raise ValueError("source SHA-256 does not match the supplied pin")
    cols = ["date", ticker_column, "close"]
    if path.suffix == ".parquet":
        df = pd.read_parquet(path, columns=cols)
    elif path.suffix == ".csv":
        df = pd.read_csv(path, usecols=cols, dtype={ticker_column: str})
    else:
        raise ValueError("only explicit local CSV and parquet inputs are supported")
    if sha256_file(path) != expected:
        raise ValueError("source changed while reading")
    return df.rename(columns={ticker_column:"ticker"})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--primary", type=Path, required=True)
    p.add_argument("--comparison", type=Path, required=True)
    p.add_argument("--primary-sha256", required=True)
    p.add_argument("--comparison-sha256", required=True)
    p.add_argument("--comparison-ticker-column", default="ticker")
    p.add_argument("--primary-source", required=True)
    p.add_argument("--comparison-source", required=True)
    p.add_argument("--local-research-rights-declared", action="store_true")
    args = p.parse_args(argv)
    try:
        if not args.local_research_rights_declared or not all(x.strip() for x in (args.primary_source,args.comparison_source)):
            raise ValueError("distinct source descriptions and declared local research permission required")
        if args.primary_source.strip() == args.comparison_source.strip() or args.primary_sha256 == args.comparison_sha256:
            raise ValueError("comparison must be a distinct declared source and source file")
        a = load(args.primary, "ticker", args.primary_sha256)
        b = load(args.comparison, args.comparison_ticker_column, args.comparison_sha256)
        result = flagged_discrepancy_review(a, b)
        result.update(primary_source=args.primary_source, comparison_source=args.comparison_source,
                      primary_sha256=args.primary_sha256, comparison_sha256=args.comparison_sha256,
                      rights_independently_verified=False, source_independence_verified=False,
                      public_release_cleared=False)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (ValueError, OSError, TypeError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
