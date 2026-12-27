"""Render fictional native token migration and fork/airdrop entitlement review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.research.token_entitlement_review import audit


def markdown(r):
    lines = [
        "# Fictional token migration and distribution review",
        "",
        r["scope"],
        "",
        "| Review | Action | State | Entitled new atomic units | Applied old debit | Applied new credit |",
        "|---|---|---|---:|---:|---:|",
    ]

    def amt(v):
        return "withheld" if v is None else v["numerator"] + "/" + v["denominator"]

    for row in r["reviews"]:
        for a in row["actions"]:
            lines.append(
                f"| {row['review_at']} | {a['action']} | {a['state']} | {amt(a['entitled_target_atomic'])} | {a['applied_old_debit_atomic']} | {a['applied_new_credit_atomic']} |"
            )
    lines.extend(["", "## Reference valuation (minor USD, conditional)", ""])
    for row in r["reviews"]:
        lines.append(
            f"- {row['review_at']}: {row['status']}; supported subtotal {amt(row['supported_reference_subtotal_minor_not_total'])}; complete reference total {amt(row['conditional_complete_reference_total_minor'])}."
        )
    lines.extend(
        [
            "",
            "## Boundaries",
            "",
            *(f"- {v}" for v in r["limitations"]),
            "",
            f"Receipt: `{r['receipt_sha256']}`",
        ]
    )
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        if not a.input.is_file() or a.input.is_symlink() or a.input.stat().st_size > 4 * 1024**2:
            raise ValueError("bounded local nonsymlink fixture required")
        r = audit(a.input.read_bytes())
        print(markdown(r) if a.format == "markdown" else json.dumps(r, indent=2, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
