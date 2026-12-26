"""Probe or replay an evaluator first-run local diagnostic."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import trial_install_readiness as readiness  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("probe")
    for name in ("directory", "repo", "archive", "extraction"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--include-full-stack", action="store_true")
    v = sub.add_parser("verify-recorded")
    v.add_argument("--directory", type=Path, required=True)
    v.add_argument("--observation-sha256", required=True)
    v.add_argument("--readiness-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "probe":
            result = readiness.create(args.directory, args.repo, args.revision, args.archive,
                                      args.archive_sha256, args.extraction, args.include_full_stack)
        else:
            result = readiness.verify(args.directory, args.observation_sha256, args.readiness_sha256)
    except (ValueError, OSError, TypeError, KeyError, RecursionError, subprocess.SubprocessError, zipfile.BadZipFile):
        print('{"error":"trial_install_readiness_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
