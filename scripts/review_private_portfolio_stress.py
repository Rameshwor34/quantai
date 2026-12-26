"""Review independently pinned private valuation/stress receipts; redacted local output only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from quantai.multicurrency.intake import MAX_BYTES as PORTFOLIO_SOURCE_MAX  # noqa: E402
from quantai.multicurrency.private_stress import MAX_RECEIPT_BYTES as STRESS_RECEIPT_MAX  # noqa: E402
from quantai.multicurrency.private_stress import MAX_SCENARIO_BYTES  # noqa: E402
from quantai.multicurrency.replay import MAX_RECEIPT_BYTES as PORTFOLIO_RECEIPT_MAX  # noqa: E402
from quantai.multicurrency.replay import checked_path, read_bounded  # noqa: E402
from quantai.multicurrency.stress_review import (  # noqa: E402
    MAX_REVIEW_BYTES,
    SOURCE_CLASSES,
    digest,
    review_bytes,
    verify_review,
)
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="write a fresh redacted manifest or HTML review")
    verify = commands.add_parser("verify", help="exact redacted review recomposition with independent pins")
    for sub in (create, verify):
        sub.add_argument("--portfolio-receipt", type=Path, required=True)
        sub.add_argument("--stress-receipt", type=Path, required=True)
        sub.add_argument("--expected-portfolio-receipt-sha256", required=True)
        sub.add_argument("--expected-stress-receipt-sha256", required=True)
        sub.add_argument("--portfolio-source-class", choices=sorted(SOURCE_CLASSES), required=True)
        sub.add_argument("--scenario-source-class", choices=sorted(SOURCE_CLASSES), required=True)
        sub.add_argument("--format", choices=["json", "html"], required=True)
        sub.add_argument("--original-portfolio", type=Path, help="optional original private source, all four flags required")
        sub.add_argument("--original-scenarios", type=Path)
        sub.add_argument("--expected-original-portfolio-sha256")
        sub.add_argument("--expected-original-scenarios-sha256")
    create.add_argument("--out", type=Path, required=True, help="fresh output of chosen format; no overwrite")
    verify.add_argument("--review", type=Path, required=True)
    verify.add_argument("--expected-review-sha256", required=True)
    args = parser.parse_args()
    try:
        original_args = (args.original_portfolio,args.original_scenarios,
                         args.expected_original_portfolio_sha256,args.expected_original_scenarios_sha256)
        if any(v is not None for v in original_args) and any(v is None for v in original_args):
            raise ValueError("original-source mode requires all four optional fields")
        original = None
        if all(v is not None for v in original_args):
            original = (read_bounded(args.original_portfolio, PORTFOLIO_SOURCE_MAX),
                        read_bounded(args.original_scenarios, MAX_SCENARIO_BYTES),
                        args.expected_original_portfolio_sha256,args.expected_original_scenarios_sha256)
        p = read_bounded(args.portfolio_receipt, PORTFOLIO_RECEIPT_MAX)
        s = read_bounded(args.stress_receipt, STRESS_RECEIPT_MAX)
        options = dict(expected_portfolio_receipt_sha256=args.expected_portfolio_receipt_sha256,
                       expected_stress_receipt_sha256=args.expected_stress_receipt_sha256,
                       portfolio_source_class=args.portfolio_source_class,scenario_source_class=args.scenario_source_class,
                       originals=original,format=args.format)
        if args.command == "create":
            if args.out.suffix != "."+args.format:
                raise ValueError("output extension must match review format")
            blob = review_bytes(p,s,**options)
            write_receipt(checked_path(args.out,existing_file=False),blob)
            result = {"review_sha256":digest(blob),"bytes":len(blob),"commercial_release_cleared":False}
        else:
            raw = read_bounded(args.review, MAX_REVIEW_BYTES)
            result = verify_review(raw,p,s,expected_review_sha256=args.expected_review_sha256,**options)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,OSError,ArithmeticError) as exc:
        code = "local_file_operation_failed" if isinstance(exc,OSError) else "private_stress_review_rejected"
        print(json.dumps({"error":code}),file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
