"""Create or verify the local rights decision packet; no licensing actions."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research import rights_decision_kit as kit  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("create", "verify"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--expected-private-proof-sha256")
    a = parser.parse_args()
    try:
        args = (a.repo, a.revision, a.source, a.source_sha256)
        if a.command == "create" and a.expected_private_proof_sha256 is None:
            result = kit.create(a.directory, *args)
        elif a.command == "verify" and a.expected_private_proof_sha256 is not None:
            result = kit.verify(a.directory, a.expected_private_proof_sha256, *args)
        else:
            raise ValueError("incorrect pin arguments")
    except (ValueError, OSError, RecursionError, TypeError, subprocess.SubprocessError):
        print('{"error":"rights_decision_kit_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
