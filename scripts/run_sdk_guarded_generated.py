"""Check or explicitly execute a fixed generated SDK resource-guarded run."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.sdk_guarded_generated_run import guarded_paths  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "budget", "admission"):
        parser.add_argument("--"+name, type=Path, required=True)
        parser.add_argument("--"+name+"-sha256", required=True)
    parser.add_argument("--execute-generated-fixtures", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        raw = guarded_paths(args.manifest, args.manifest_sha256, args.budget, args.budget_sha256,
                            args.admission, args.admission_sha256, execute=args.execute_generated_fixtures,
                            output=args.output)
        sys.stdout.buffer.write(raw)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        print("Guarded generated run refused: check exact reviewed fixtures, resource receipt, pins and fresh output.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
