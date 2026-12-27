"""Offline fictional signed normalized-equity target grid, not execution."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.portfolio.signed_target_grid import audit


def markdown(r):
    lines = [
        "# Fictional signed target grid",
        "",
        r["scope"],
        "",
        f"Decision {r['decision_at']}; {r['status']}; candidates {r['enumeration']['declared_grid_candidate_count']}; "
        f"enumerated {r['enumeration']['enumerated_count']}; feasible {r['enumeration']['feasible_count']}.",
        "",
        "| Conditional comparator | Feasible | Gross bp | Net bp | Debt bp | Posted bp | Free bp | Prior variance |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]

    def rational(v):
        return "withheld" if v is None else v["numerator"] + "/" + v["denominator"]

    for name, k in [
        ("Signed grid target", "minimum_prior_variance_signed_grid_target"),
        ("Long-only subset of same mandate", "minimum_prior_variance_long_only_subset_same_mandate"),
        ("Declared reference", "explicit_reference"),
        ("All cash", "all_cash_zero_debt_comparator"),
    ]:
        v = r[k]
        if v is None:
            lines.append(f"| {name} | withheld | — | — | — | — | — | — |")
            continue
        lines.append(
            f"| {name} | {v['feasible']} | {v['gross_bps']} | {v['net_bps']} | {v['debt_principal_bps']} | "
            f"{v['minimum_posted_collateral_bps']} | {v['free_cash_bps']} | {rational(v['prior_period_variance'])} |"
        )
    lines.extend(["", "## Stipulated signed target details", ""])
    target = r["minimum_prior_variance_signed_grid_target"]
    if target is None:
        lines.append("No complete feasible target reported; limits were not relaxed.")
    else:
        for k, w in target["weights_bps"].items():
            lines.append(f"- {k}: {w} normalized basis points.")
        lines.append(
            f"- Restricted short proceeds: {target['restricted_short_proceeds_bps']}; never spendable."
        )
        lines.append(
            f"- Separate fixed-period financing carry: {rational(target['stipulated_period_financing_carry']['net'])}."
        )
        lines.append(
            f"- Independent B21 normalized book: `{target['separate_B21_normalized_book_witness']['constructed_fictional_book_receipt_sha256']}`."
        )
    if target is not None:
        lines.extend(
            [
                "",
                "## Signed sample variance contributions",
                "",
                "| Fictional asset | Component variance | Signed variance share |",
                "|---|---:|---:|",
            ]
        )
        for k, v in target["signed_component_variance"].items():
            shares = target["signed_variance_shares"]
            lines.append(f"| {k} | {rational(v)} | {rational(None if shares is None else shares[k])} |")
        lines.extend(
            [
                "",
                "## Fixed-target post-selection stress (not optimized or acted on)",
                "",
                "| Stipulated stress | Equity minor | Gross / equity | Net / equity | Eligible shortfall | Status |",
                "|---|---:|---:|---:|---:|---|",
            ]
        )
        for stress in target["separate_B21_normalized_book_witness"]["post_selection_stress_diagnostics"]:
            lines.append(
                f"| {stress['id']} | {rational(stress['equity_nav_minor'])} | "
                f"{rational(stress['gross_risky_exposure_to_equity'])} | {rational(stress['net_risky_exposure_to_equity'])} | "
                f"{rational(stress['collateral_shortfall_minor'])} | {stress['overall_status']} |"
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
