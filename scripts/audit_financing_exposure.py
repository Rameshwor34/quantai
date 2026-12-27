"""Render fictional fixed-opening signed exposure and financing constraints locally."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

from quantai.portfolio.financing_exposure import audit


def _show(v):
    if v is None:
        return "withheld / unknown"
    f = Fraction(int(v["numerator"]), int(v["denominator"]))
    return str(f)


def markdown(report):
    lines = [
        "# Signed exposure and scenario financing review",
        "",
        report["scope"],
        "",
        f"Valuation: {report['valuation_at']}; currency: {report['base_currency']}",
        f"Complete declared opening support: {report['complete_opening_evidence']}",
        "",
        "| Scenario | Equity NAV (minor) | Gross / equity | Net / equity | Free cash (minor) | Collateral gap (minor) | Status |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in report["scenarios"]:
        lines.append(
            f"| {r['id']} | {_show(r['equity_nav_minor'])} | "
            f"{_show(r['gross_risky_exposure_to_equity'])} | {_show(r['net_risky_exposure_to_equity'])} | "
            f"{_show(r['free_cash_available_minor'])} | {_show(r['collateral_shortfall_minor'])} | "
            f"{r['overall_status']} |"
        )
    lines.extend(["", "## Mark and loan coverage", ""])
    for p in report["opening_coverage"]["positions"]:
        lines.append(
            f"- {p['instrument']}: {p['mark_status']}; borrow {p['borrow_status']}; "
            f"current marked minor {_show(p['opening_marked_minor'])}; "
            f"obsolete reference {_show(p['obsolete_reference_minor_not_nav'])}."
        )
    lines.extend(["", "## Separate opening pockets (declared, not authenticated)", ""])
    balances = report["opening_coverage"]["opening_balances_as_declared_not_independently_verified"]
    if balances is None:
        lines.append("Opening ledger not yet observed.")
    else:
        lines.extend(f"- {k}: {v}" for k, v in balances.items())
    lines.extend(["", "## Simple scenario accrual and collateral", ""])
    for s in report["scenarios"]:
        lines.append(f"**{s['id']}**")
        lines.append(
            f"- Eligible collateral: {_show(s['eligible_collateral_minor'])}; "
            f"required collateral: {_show(s['required_collateral_minor'])}."
        )
        call = s["hypothetical_cash_only_call"]
        if call is not None:
            lines.append(
                f"- Hypothetical cash-only requirement: {call['required_new_cash_minor']}; "
                f"free-cash gap: {call['free_cash_gap_minor']}; "
                f"gap preserving floor: {call['free_cash_gap_preserving_stipulated_floor_minor']}; "
                f"{call['status']}. No transfer."
            )
        a = s["accrual"]
        if a is None:
            lines.append("- Accrual withheld with incomplete opening coverage.")
        else:
            lines.append(
                f"- Income: {_show(a['income_minor'])}; expense: {_show(a['expense_minor'])}; "
                f"net: {_show(a['net_accrual_minor'])}; not posted or spendable."
            )
            lines.extend(
                f"- {k}: signed accrued minor units {_show(v)}" for k, v in a["by_balance_minor"].items()
            )
            lines.extend(
                f"- {k}: signed loan fee minor units {_show(v)}"
                for k, v in a["borrow_fee_signed_minor_by_instrument"].items()
            )
        lines.append("")
    lines.extend(["", "## Stipulated constraints", ""])
    for s in report["scenarios"]:
        lines.append(f"**{s['id']}**")
        lines.extend(f"- {k}: {v}" for k, v in s["constraint_status"].items())
        lines.append("")
    lines.extend(
        [
            "## Boundaries",
            "",
            *(f"- {v}" for v in report["limitations"]),
            "",
            f"Canonical receipt: `{report['receipt_sha256']}`",
        ]
    )
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        if not a.fixture.is_file() or a.fixture.is_symlink() or a.fixture.stat().st_size > 4 * 1024**2:
            raise ValueError("bounded local nonsymlink fixture required")
        result = audit(a.fixture.read_bytes())
        print(markdown(result) if a.format == "markdown" else json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
