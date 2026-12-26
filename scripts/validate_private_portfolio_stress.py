"""Local private hypothetical portfolio stress and independently pinned exact verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.multicurrency.intake import MAX_BYTES  # noqa: E402
from quantai.multicurrency.model import canonical  # noqa: E402
from quantai.multicurrency.private_stress import (  # noqa: E402
    MAX_RECEIPT_BYTES,
    MAX_SCENARIO_BYTES,
    receipt_bytes,
    verify_against_sources,
)
from quantai.multicurrency.replay import checked_path, read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="private aggregate preview; optional fresh receipt")
    verify = commands.add_parser("verify", help="exact recomputation with independent pins for both inputs and receipt")
    for sub in (create, verify):
        sub.add_argument("--portfolio", type=Path, required=True)
        sub.add_argument("--scenarios", type=Path, required=True)
    create.add_argument("--out", type=Path, help="optional new aggregate receipt; no overwrite")
    verify.add_argument("--receipt", type=Path, required=True)
    for kind in ("portfolio", "scenarios", "receipt"):
        verify.add_argument(f"--expected-{kind}-sha256", required=True)
    args = parser.parse_args()
    try:
        portfolio = read_bounded(args.portfolio, MAX_BYTES)
        scenarios = read_bounded(args.scenarios, MAX_SCENARIO_BYTES)
        if args.command == "create":
            result = receipt_bytes(portfolio, scenarios)
            if args.out is not None:
                write_receipt(checked_path(args.out, existing_file=False), result)
        else:
            receipt = read_bounded(args.receipt, MAX_RECEIPT_BYTES)
            result = canonical(verify_against_sources(
                receipt, portfolio, scenarios, expected_receipt_sha256=args.expected_receipt_sha256,
                expected_portfolio_sha256=args.expected_portfolio_sha256,
                expected_scenarios_sha256=args.expected_scenarios_sha256,
            )) + b"\n"
        print(result.decode("ascii"), end="")
    except (ValueError, OSError, ArithmeticError) as exc:
        error = "local_file_operation_failed" if isinstance(exc, OSError) else "private_stress_rejected"
        print(json.dumps({"error": error}, separators=(",", ":")), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
