"""Review one fictional, fixed-clock volatility regime probability diagnostic."""

import argparse
import json
from pathlib import Path

from quantai.research.volatility_regime_probability import regime_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            regime_review(json.loads(args.input.read_text(encoding="utf-8-sig"))), indent=2, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
