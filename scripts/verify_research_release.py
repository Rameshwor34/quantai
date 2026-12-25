"""Verify documentation, committed public bytes, repository hygiene and CLI admission."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.release_preflight import release_preflight  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=ROOT)
    p.add_argument("--revision", required=True)
    p.add_argument("--smoke", action="store_true", help="execute available documented --help parsers in a clean matching checkout")
    args = p.parse_args()
    print(json.dumps(release_preflight(args.repo, args.revision, smoke=args.smoke), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
