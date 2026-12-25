"""Compare two research campaigns on an explicitly matching market/calendar."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.campaign_compare import compare_campaign_market  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--market", choices=["equities", "crypto"], required=True)
    args = p.parse_args()
    print(json.dumps(compare_campaign_market(args.before, args.after, args.market), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
