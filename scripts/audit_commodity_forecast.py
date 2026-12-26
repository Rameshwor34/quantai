"""Read the exact admitted World Bank workbook and run the frozen retrospective Brent study."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Small deterministic local fit; no model persistence or paid resources.
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.commodity_forecast import _canonical, audit_commodity_forecast  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path,
                        help="explicit local directory containing the admitted workbook and receipt")
    args = parser.parse_args()
    try:
        result = audit_commodity_forecast(args.source_dir)
    except (ValueError, OSError, ArithmeticError) as exc:
        print("commodity study rejected: " + type(exc).__name__, file=sys.stderr)
        return 2
    print(_canonical(result).decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
