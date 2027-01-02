"""Local generated-only one-observation conditional volatility review."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.portfolio.garch_conditional_review import evaluate  # noqa: E402

PANELS = ROOT / "apps/web/public/data/returns"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--equity-panel", type=Path, default=PANELS / "equity_sectors.json")
    p.add_argument("--crypto-panel", type=Path, default=PANELS / "crypto_majors.json")
    a = p.parse_args()
    try:
        paths = [a.equity_panel, a.crypto_panel]
        if any(not f.is_file() or f.is_symlink() or f.stat().st_size > 4 * 1024**2 for f in paths):
            raise ValueError("bounded local nonsymlink pinned fixtures required")
        print(json.dumps(evaluate(*(f.read_bytes() for f in paths)), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
