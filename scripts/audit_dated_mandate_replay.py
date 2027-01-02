"""Render fictional dated mandate replay and explicit decision receipts locally."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.portfolio.dated_mandate_replay import audit  # noqa: E402


def markdown(r):
    lines = [
        "# Dated mandate replay",
        "",
        r["scope"],
        "",
        "| Decision | Active revision | Known head | Settled claim | Withdrawal | Opening NAV | Closing NAV |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for d in r["decision_records"]:
        ledger = d["native_report"]["ledger"]
        lines.append(
            f"| {d['decision_at']} | {d['active_revision_id']} | {d['known_revision_head_id']} | "
            f"{d['settled_previous_minor']} | {d['withdrawn_free_cash_minor']} | "
            f"{ledger['opening_nav_minor']} | {ledger['postcost_nav_minor']} |"
        )
    lines.extend(["", "## Immutable decision records", ""])
    for d in r["decision_records"]:
        lines.append(
            f"- {d['decision_at']} active {d['active_revision_id']}; policy keys changed: "
            f"{d['policy_top_level_keys_changed']}; decision receipt `{d['decision_sha256']}`."
        )
    if r["blocker"] is not None:
        lines.extend(["", "## Stopped without a new allocation", "", str(r["blocker"])])
    lines.extend(["", r["limitations"], "", f"Receipt: `{r['receipt_sha256']}`"])
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        if not a.input.is_file() or a.input.is_symlink() or a.input.stat().st_size > 4 * 1024**2:
            raise ValueError("bounded local nonsymlink input required")
        r = audit(a.input.read_bytes())
        print(markdown(r) if a.format == "markdown" else json.dumps(r, indent=2, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
