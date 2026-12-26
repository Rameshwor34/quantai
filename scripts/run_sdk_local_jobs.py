"""Run or exactly verify a bounded local SDK job specification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.sdk_local_jobs import run, verify  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verify-completion-sha256")
    a = parser.parse_args()
    try:
        if a.verify_completion_sha256 is None:
            result = run(a.manifest, a.manifest_sha256, a.output_dir)
        else:
            result = verify(a.manifest, a.manifest_sha256, a.output_dir, a.verify_completion_sha256)
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("SDK jobs refused: check local job spec, pins, output directory and recorded completion.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
