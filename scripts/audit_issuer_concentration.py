"""Offline fixed-basket issuer concentration, with explicit incomplete NAV coverage."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

from quantai.multicurrency.issuer_concentration import audit


def _show(value, *, share=False):
    if value is None:
        return "withheld / unknown"
    f = Fraction(int(value["numerator"]), int(value["denominator"]))
    return f"{float(f) * 100:.4f}%" if share else f"{f.numerator}/{f.denominator}"


def render_markdown(report):
    c = report["coverage"]
    lines = [
        "# Dated issuer concentration and valuation coverage",
        "",
        report["scope"],
        "",
        f"Valuation: {report['valuation_at']}; base currency: {report['base_currency']}",
        f"Complete NAV (base minor units): {_show(c['complete_nav_base_minor'])}",
        f"Known current subtotal, not complete NAV: {_show(c['known_current_base_subtotal_minor_not_nav'])}",
        f"Unvalued positions: {c['unvalued_position_count']}; stale reference count: {c['stale_reference_position_count']}; "
        f"absent mark count: {c['no_observed_mark_position_count']}",
        f"Obsolete reference subtotal at admitted current FX, **not NAV**: "
        f"{_show(c['obsolete_reference_subtotal_at_current_fx_not_nav'])}",
        "",
        "| Instrument | Issuer | Sector | Mark state | Current base minor value | Complete NAV weight |",
        "|---|---|---|---|---:|---:|",
    ]
    for r in report["positions"]:
        lines.append(
            f"| {r['instrument']} | {r['economic_issuer_id'] or r['identity_status']} | "
            f"{r['sector_id'] or r['sector_status']} | {r['mark_status']} | "
            f"{_show(r['current_base_value_minor'])} | {_show(r['complete_nav_weight'], share=True)} |"
        )
    for key in ("issuer_concentration", "sector_concentration"):
        section = report[key]
        lines.extend(
            [
                "",
                f"## {key.replace('_', ' ').title()}",
                f"Cap status: {section['portfolio_cap_status']}; unmapped positions: {section['unmapped_position_count']}",
                f"Exact unmapped weight of complete NAV: {_show(section['unmapped_weight_of_complete_nav'], share=True)}",
                "| Group | Known current subtotal | Complete NAV weight | Lower / upper bounds | Cap status |",
                "|---|---:|---:|---|---|",
            ]
        )
        for row in section["groups"]:
            lines.append(
                f"| {row['group']} | {_show(row['known_current_base_subtotal_minor'])} | "
                f"{_show(row['complete_group_weight'], share=True)} | "
                f"{_show(row['group_weight_lower_bound'], share=True)} / "
                f"{_show(row['group_weight_upper_bound'], share=True)} | {row['cap_status']} |"
            )
    lines.extend(["", report["limitations"], "", f"Canonical receipt: `{report['receipt_sha256']}`"])
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--intake", type=Path, required=True)
    p.add_argument("--security-master", type=Path, required=True)
    p.add_argument("--mapping", type=Path, required=True)
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        files = (a.intake, a.security_master, a.mapping)
        if any(not f.is_file() or f.is_symlink() or f.stat().st_size > 4 * 1024**2 for f in files):
            raise ValueError("bounded local nonsymlink JSON inputs required")
        report = audit(*(f.read_bytes() for f in files))
        print(
            render_markdown(report)
            if a.format == "markdown"
            else json.dumps(report, indent=2, allow_nan=False)
        )
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
