"""Local report for channel-specific conditional fictional impact sensitivity."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.backtest.impact_channel_sensitivity import audit


def markdown(r):
    def q(x):
        return "withheld" if x is None else x["numerator"] + "/" + x["denominator"]

    lines = [
        "# Fictional temporary and persistent price-response sensitivity",
        "",
        r["scope"],
        "",
        "| Fixed calibrated synthetic form | Coefficient bp | Later MSE bp² | Later MAE bp |",
        "|---|---:|---:|---:|",
    ]
    for k, v in r["calibration"]["temporary_forms_fixed_no_evaluation_selection"].items():
        lines.append(
            f"| {k} | {q(v['coefficient_bps'])} | {q(v['evaluation']['mean_squared_error_bps2'])} | {q(v['evaluation']['mean_absolute_error_bps'])} |"
        )
    lines.extend(
        [
            "",
            "## Identical stipulated path",
            "",
            "| Model | Completed steps | Final impacted marked NAV minor | Full path difference vs zero impact |",
            "|---|---:|---:|---:|",
        ]
    )
    for k, v in r["fixed_path_profiles"].items():
        diff = r["matched_comparison_vs_zero_impact"][k]
        lines.append(
            f"| {k} | {v['completed_steps']} | {q(v['full_path_impacted_marked_nav_minor'])} | {q(diff['full_path_nav_difference_vs_zero_impact_minor'])} |"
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
