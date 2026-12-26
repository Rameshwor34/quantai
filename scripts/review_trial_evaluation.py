"""Create, independently verify or compare recorded local generated trial summaries."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import trial_evaluation_summary as summary  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "verify"):
        p = sub.add_parser(name)
        for field in ("directory", "repo", "archive", "trial-root", "readiness-root"):
            p.add_argument("--"+field, type=Path, required=True)
        for field in ("revision", "archive-sha256", "trial-sha256", "observation-sha256", "readiness-sha256"):
            p.add_argument("--"+field, required=True)
        if name == "verify":
            p.add_argument("--expected-private-proof-sha256", required=True)
    p = sub.add_parser("compare-recorded")
    p.add_argument("--first", type=Path, required=True)
    p.add_argument("--first-proof-sha256", required=True)
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--second-proof-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "compare-recorded":
            result = summary.compare_recorded(args.first, args.first_proof_sha256, args.second,
                                              args.second_proof_sha256)
        else:
            inputs = (args.repo, args.revision, args.archive, args.archive_sha256, args.trial_root,
                      args.trial_sha256, args.readiness_root, args.observation_sha256, args.readiness_sha256)
            result = (summary.create(args.directory, *inputs) if args.command == "create" else
                      summary.verify(args.directory, args.expected_private_proof_sha256, *inputs))
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, RecursionError,
            subprocess.SubprocessError, zipfile.BadZipFile):
        print('{"error":"trial_evaluation_summary_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
