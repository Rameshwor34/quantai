"""Locally derive one annual SEC tagged-revenue/average-assets feature without mixing accessions."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.sec_annual_asset_turnover import receipt, receipt_sha256  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--expected-manifest-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        data = receipt(a.source_dir, a.expected_manifest_sha256)
        write_receipt(a.out, data)
        print(receipt_sha256(data))
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError) as exc:
        print(f"withheld: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
