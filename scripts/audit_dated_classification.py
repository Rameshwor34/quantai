"""Run generated point-in-time classification and credit eligibility review."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.dated_classification_review import dated_classification_review  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            dated_classification_review(json.loads(args.input.read_text(encoding="utf-8-sig"))),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
