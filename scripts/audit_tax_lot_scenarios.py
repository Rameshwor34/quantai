"""Offline fictional tax-lot overlay on a pinned B19 rebalance case."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.portfolio.tax_lot_scenarios import audit


def markdown(report):
    lines = [
        "# Fictional stated-basis tax-lot review",
        "",
        report["scope"],
        "",
        f"Decision {report['decision_at']}; {report['currency']} minor units.",
        "",
        "| Candidate / profile | Lot allocation | Model tax | Post-tax NAV | Free cash | Feasible |",
        "|---|---|---:|---:|---:|---|",
    ]
    for c in report["candidates"]:
        if not c["tax_profiles"]:
            lines.append(f"| {c['id']} | {c['status']} | unknown | unknown | unknown | no |")
        for p in c["tax_profiles"]:
            values = list(p["alternatives"])
            if p["exact_search"]["min_tax_allocation"] is not None:
                values.append(p["exact_search"]["min_tax_allocation"])
            for a in values:
                t = a["after_tax"]
                lines.append(
                    f"| {c['id']} / {p['id']} | {a['allocation_policy']} | {a['modeled_tax_debit_minor']} | "
                    f"{t['post_tax_nav_minor']} | {t['free_cash_minor']} | {t['feasible']} |"
                )
    lines.extend(["", "## Complete or withheld fixed-quantity search", ""])
    for c in report["candidates"]:
        for p in c["tax_profiles"]:
            s = p["exact_search"]
            lines.append(
                f"- {c['id']} / {p['id']}: {s['status']}; allocations {s['allocation_count']}; "
                f"minimum tax {s['minimum_modeled_tax_minor']}."
            )
    lines.extend(
        [
            "",
            "## Finite reported candidate comparison",
            "",
            "Worst terminal NAV is in minor units × 10,000, reflecting the current stipulated disposal debit only.",
            "",
            "| Profile / candidate | Allocation | Disposed units by lot | Pre-tax worst | Post-tax worst | Non-dominated among reported feasible |",
            "|---|---|---|---:|---:|---|",
        ]
    )
    for comparison in report["finite_reported_candidate_comparisons"]:
        for v in comparison["alternatives"]:
            allocation = ", ".join(f"{k}={n}" for k, n in v["disposed_units_by_lot"].items() if n) or "none"
            lines.append(
                f"| {comparison['profile_id']} / {v['candidate_id']} | {v['allocation_policy']} | {allocation} | "
                f"{v['pre_tax_worst_terminal_nav_minor_x10000']} | {v['post_tax_worst_terminal_nav_minor_x10000']} | "
                f"{v['non_dominated_among_reported_feasible']} |"
            )
    lines.extend(
        [
            "",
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
    p.add_argument("--rebalance-case", required=True, type=Path)
    p.add_argument("--tax-scenarios", required=True, type=Path)
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        files = (a.rebalance_case, a.tax_scenarios)
        if any(not f.is_file() or f.is_symlink() or f.stat().st_size > 4 * 1024**2 for f in files):
            raise ValueError("bounded nonsymlink local JSON inputs required")
        report = audit(*(f.read_bytes() for f in files))
        print(markdown(report) if a.format == "markdown" else json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
