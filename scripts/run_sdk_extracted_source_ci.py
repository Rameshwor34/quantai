"""Run or verify reviewed no-Git public-source generated CI, no installation."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.paper.model import canonical  # noqa: E402
from quantai.research.validation_change_control import digest  # noqa: E402
from quantai.sdk_extracted_source_ci import RUNTIME, profile, run, verify  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("profile")
    for action in ("run", "verify"):
        a = sub.add_parser(action)
        a.add_argument("--archive", type=Path, required=True)
        a.add_argument("--revision", required=True)
        a.add_argument("--archive-sha256", required=True)
        a.add_argument("--inventory-sha256", required=True)
        a.add_argument("--workdir", type=Path, required=True)
        if action == "run":
            a.add_argument("--execute-reviewed-generated", action="store_true")
        else:
            a.add_argument("--review-sha256", required=True)
    args = p.parse_args()
    try:
        if args.action == "profile":
            current = profile()
            actual = digest(canonical(current))
            print(json.dumps({"runtime_profile": current, "runtime_profile_sha256": actual,
                              "matches_reviewed_profile": actual == RUNTIME}, sort_keys=True))
            return 0
        common = (args.archive, args.revision, args.archive_sha256, args.inventory_sha256, args.workdir)
        if args.action == "run":
            sys.stdout.buffer.write(run(*common, execute=args.execute_reviewed_generated))
        else:
            print(json.dumps(verify(*common, args.review_sha256), sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, ImportError, OverflowError, RecursionError):
        print("Reviewed source CI refused: check exact archive/revision, runtime, extraction and receipt pins.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
