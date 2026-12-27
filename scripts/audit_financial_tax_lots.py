"""Run one local stipulated tax-lot scenario."""

import argparse
import json
from pathlib import Path

from quantai.portfolio.tax_lot_sensitivity import tax_lot_review


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path)
    args = p.parse_args()
    print(
        json.dumps(
            tax_lot_review(json.loads(args.input.read_text(encoding="utf-8-sig"))),
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
