"""Print documentary clock and calendar witness, never actual market values."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.reference_endpoint_clock import review  # noqa: E402


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
