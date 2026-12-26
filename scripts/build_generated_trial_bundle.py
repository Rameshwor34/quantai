"""Build, verify or extract a local generated-only trial handoff."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import generated_trial_bundle as bundle  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("build", "verify", "extract"))
    for k in ("archive", "repo", "static-root", "static-file"):
        p.add_argument("--"+k, type=Path, required=True)
    for k in ("revision", "static-pin", "base-path"):
        p.add_argument("--"+k, required=True)
    p.add_argument("--expected-archive-sha256")
    p.add_argument("--directory", type=Path)
    a = p.parse_args()
    args = (a.repo, a.revision, a.static_root, a.static_file, a.static_pin, a.base_path)
    try:
        if a.command == "build" and a.expected_archive_sha256 is None and a.directory is None:
            result = bundle.build(a.archive, *args)
        elif a.command == "verify" and a.expected_archive_sha256 is not None and a.directory is None:
            result = bundle.verify(a.archive, a.expected_archive_sha256, *args)
        elif a.command == "extract" and a.expected_archive_sha256 is not None and a.directory is not None:
            result = bundle.extract(a.directory, a.archive, a.expected_archive_sha256, *args)
        else:
            raise ValueError("wrong command arguments")
    except (ValueError, OSError, RecursionError, TypeError, ArithmeticError, KeyError, subprocess.SubprocessError):
        print('{"error":"generated_trial_bundle_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
