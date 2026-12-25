"""Print post-hoc aggregate robustness receipt; never modifies replays."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.posthoc_robustness import audit_posthoc  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--equities", type=Path, required=True)
    parser.add_argument("--crypto", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit_posthoc({"equities":args.equities,"crypto":args.crypto}), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
