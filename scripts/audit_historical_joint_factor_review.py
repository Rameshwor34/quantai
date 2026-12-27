"""Private local pinned Treasury and H.10 joint reference review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.research.historical_joint_factor_review import audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--h10-source-dir", type=Path, default=None)
    a = p.parse_args()
    try:
        print(json.dumps(audit(a.source_dir, a.h10_source_dir), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
