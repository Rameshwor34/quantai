"""Plan or explicitly run a fixed-generated multi-scenario SDK acceptance suite."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research.validation_change_control import digest, pin  # noqa: E402
from quantai.sdk_generated_ci_acceptance import run  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--suite-sha256", required=True)
    parser.add_argument("--execute-generated-suite", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expected-report-sha256")
    args = parser.parse_args()
    try:
        if args.expected_report_sha256:
            pin(args.expected_report_sha256)
        raw = run(args.suite, args.suite_sha256, execute=args.execute_generated_suite, output=args.output)
        sys.stdout.buffer.write(raw)
        if args.expected_report_sha256 and digest(raw) != args.expected_report_sha256:
            return 3
        return 0 if json.loads(raw)["status"] != "suite_acceptance_failed" else 3
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, KeyError):
        print("Generated suite refused: check exact pins, case expectations, capacity and fresh local output.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
