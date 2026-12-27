"""Review a fictional global turnover conversion with issue-clock FX support."""

import argparse
import json
from pathlib import Path

from quantai.data.cross_currency_turnover import cross_currency_turnover


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            cross_currency_turnover(json.loads(args.input.read_text(encoding="utf-8-sig"))),
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
