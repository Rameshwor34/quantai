"""Source-pinned local reference-FX forecast study; aggregate retrospective research only."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.fx_reference_forecast import audit_fx_forecast, canonical  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path,
                        help="local directory with the exact pinned archive and source receipt")
    args = parser.parse_args()
    try:
        result = audit_fx_forecast(args.source_dir)
    except (ValueError, OSError, ArithmeticError) as exc:
        print("FX reference study rejected: " + type(exc).__name__, file=sys.stderr)
        return 2
    print(canonical(result).decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
