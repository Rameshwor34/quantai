"""Print a precision sensitivity report from the two fixed public CPI archives."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import bls_proxy_precision as precision  # noqa: E402
from quantai.research import bls_release_gap_surprise as release  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive-2024", type=Path, required=True)
    p.add_argument("--archive-2025", type=Path, required=True)
    a = p.parse_args()
    try:
        result = precision.audit(native.read_local(a.archive_2024, limit=release.MAX_BYTES),
                                 native.read_local(a.archive_2025, limit=release.MAX_BYTES))
        sys.stdout.buffer.write(native.canonical_json(result) + b"\n")
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print(json.dumps({"status": "blocked", "reason": "invalid fixed archive or precision input"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
