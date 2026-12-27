"""Run offline fictional joint mark-shock and constrained liquidation accounting."""

import argparse
import json
from pathlib import Path

from quantai.portfolio.joint_liquidation_review import joint_liquidation_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            joint_liquidation_review(json.loads(args.input.read_text(encoding="utf-8-sig"))),
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
