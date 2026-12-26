"""Run or verify the offline fixed-generated SDK acceptance CI workflow."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.validation_change_control import digest, pin  # noqa: E402
from quantai.sdk_offline_ci_runner import run, verify  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workdir", type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--execute-generated-ci", action="store_true")
    mode.add_argument("--verify-ci-sha256")
    p.add_argument("--stage-timeout-seconds", type=int, default=30)
    p.add_argument("--total-timeout-seconds", type=int, default=120)
    p.add_argument("--expected-ci-sha256")
    args = p.parse_args()
    try:
        if args.verify_ci_sha256:
            if args.expected_ci_sha256:
                raise ValueError("verification uses its own exact receipt pin")
            print(json.dumps(verify(ROOT, args.workdir, args.verify_ci_sha256), sort_keys=True))
            return 0
        if args.expected_ci_sha256:
            pin(args.expected_ci_sha256)
        raw = run(ROOT, args.workdir, execute=args.execute_generated_ci,
                  stage_timeout=args.stage_timeout_seconds, total_timeout=args.total_timeout_seconds)
        sys.stdout.buffer.write(raw)
        if args.expected_ci_sha256 and digest(raw) != args.expected_ci_sha256:
            return 3
        return 0 if json.loads(raw)["status"] == "offline_generated_ci_passed" else 3
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        print("Offline generated CI refused: check frozen inputs, fresh workdir and exact review pin.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
