"""Build, verify or rehearse a narrow synthetic evaluation source kit."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import buyer_evaluation_kit as kit  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    verify = sub.add_parser("verify")
    rehearse = sub.add_parser("rehearse")
    check = sub.add_parser("verify-rehearsal")
    for cmd in (build,verify,rehearse,check):
        cmd.add_argument("--archive", type=Path, required=True)
    for cmd in (build,rehearse,check):
        cmd.add_argument("--repo", type=Path, required=True)
        cmd.add_argument("--revision", required=True)
    for cmd in (verify,rehearse,check):
        cmd.add_argument("--expected-archive-sha256", required=True)
    rehearse.add_argument("--directory", type=Path, required=True)
    check.add_argument("--directory", type=Path, required=True)
    check.add_argument("--expected-rehearsal-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            result = kit.build(args.repo,args.revision,args.archive)
        elif args.command == "verify":
            result = kit.verify(args.archive,args.expected_archive_sha256)
        elif args.command == "rehearse":
            result = kit.rehearse(args.archive,args.expected_archive_sha256,args.repo,args.revision,args.directory)
        else:
            result = kit.verify_rehearsal(args.archive,args.expected_archive_sha256,args.repo,args.revision,
                                          args.directory,args.expected_rehearsal_sha256)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,KeyError,TypeError,ArithmeticError,RecursionError,RuntimeError,
            subprocess.SubprocessError,zipfile.BadZipFile):
        print('{"error":"buyer_evaluation_kit_rejected"}',file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
