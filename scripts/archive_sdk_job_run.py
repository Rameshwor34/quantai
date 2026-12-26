"""Pack, inspect, or restore one exact completed local SDK job archive."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.sdk_job_archive import inspect, pack, restore  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    p = commands.add_parser("pack")
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--completion-sha256", required=True)
    p.add_argument("--archive", type=Path, required=True)
    i = commands.add_parser("inspect")
    i.add_argument("--archive", type=Path, required=True)
    i.add_argument("--archive-sha256", required=True)
    r = commands.add_parser("restore")
    r.add_argument("--archive", type=Path, required=True)
    r.add_argument("--archive-sha256", required=True)
    r.add_argument("--output-dir", type=Path, required=True)
    for sub in (p, i, r):
        sub.add_argument("--allow-private-native", action="store_true")
    a = parser.parse_args()
    try:
        if a.operation == "pack":
            result = pack(a.source_dir, a.completion_sha256, a.archive, allow_private=a.allow_private_native)
        elif a.operation == "inspect":
            result = inspect(a.archive, a.archive_sha256, allow_private=a.allow_private_native)
        else:
            result = restore(a.archive, a.archive_sha256, a.output_dir, allow_private=a.allow_private_native)
    except (ValueError, OSError, KeyError, TypeError, ArithmeticError):
        print("SDK archive refused: check local pin, completed inventory, archive bounds and private-native opt-in.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
