"""Verify registered graph checkpoint hashes, supports, grid and aggregate arithmetic."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.registered_checkpoint_audit import audit_registered_checkpoint  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkpoint", type=Path)
    p.add_argument("--frozen-repo", type=Path)
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--expected-sha256")
    args=p.parse_args()
    print(json.dumps(audit_registered_checkpoint(args.checkpoint,frozen_repo=args.frozen_repo,
                     data_dir=args.data_dir,expected_sha256=args.expected_sha256),indent=2,allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
