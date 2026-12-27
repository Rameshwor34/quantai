"""Offline model-only integer-lot rebalance, comparison and cash-ledger replay."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

from quantai.multicurrency.model import fields, strict_json
from quantai.portfolio.lot_rebalance import (
    SCHEMA,
    compare_lot_friction,
    optimize_lot_rebalance,
    replay_lot_rebalances,
)


def audit(payload, *, compare_friction=False):
    if not isinstance(payload, dict):
        raise ValueError("explicit scenario or replay object required")
    if payload.get("schema") == SCHEMA:
        return compare_lot_friction(payload) if compare_friction else optimize_lot_rebalance(payload)
    if payload.get("schema") == "quantai-lot-rebalance-replay-input-v1":
        fields(payload, {"schema", "entries"})
        if compare_friction:
            raise ValueError("compare individual decisions, not a chain of realized modeled holdings")
        return replay_lot_rebalances(payload["entries"])
    raise ValueError("unknown explicit lot-rebalance input schema")


def _fraction(doc):
    if doc is None:
        return "undefined"
    f = Fraction(int(doc["numerator"]), int(doc["denominator"]))
    return f"{float(f) * 100:.4f}% ({f.numerator}/{f.denominator})"


def _one(report):
    ledger = report["ledger"]
    line = [
        f"### Decision {report['decision_at']}",
        "",
        f"Currency {report['currency']}, all monetary amounts below in declared minor units.",
        f"Opening NAV: {ledger['opening_nav_minor']:,}; postcost NAV: {ledger['postcost_nav_minor']:,}",
        f"Buy / sell principal: {ledger['buy_principal_minor']:,} / {ledger['sell_principal_minor']:,}",
        f"Fee / spread: {ledger['fee_minor']:,} / {ledger['spread_minor']:,}",
        f"Free cash / unsettled claim: {ledger['closing_free_cash_minor']:,} / {ledger['closing_unsettled_minor']:,}",
        f"Gross trade over opening NAV: {_fraction(ledger['gross_turnover_over_opening_nav'])}",
        f"No-trade comparator: {report['comparison_status']}",
        f"Exact objective improvement over feasible no trade (minor × 10000; null if infeasible): "
        f"{report['no_trade_comparator_improvement_minor_x10000']}",
        "",
        "| Asset | Opening units | Buy lots | Sell lots | Closing units | Odd units retained | Postcost weight | Target deviation |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in ledger["assets"]:
        line.append(
            f"| {row['symbol']} | {row['opening_units']} | {row['buy_lots']} | {row['sell_lots']} | "
            f"{row['closing_units']} | {row['closing_odd_lot_units']} | {_fraction(row['postcost_asset_weight'])} | "
            f"{_fraction(row.get('target_weight_deviation'))} |"
        )
    if ledger["target_deviation"] is not None:
        line.extend(
            [
                "",
                "Postcost half-L1 target deviation: "
                + _fraction(ledger["target_deviation"]["half_l1_postcost_weight_deviation"]),
            ]
        )
    line.extend(["", "| Stipulated scenario | Modeled terminal NAV (minor × 10000) |", "|---|---:|"])
    for name, row in ledger["scenarios"].items():
        line.append(f"| {name} | {row['terminal_nav_minor_x10000']} |")
    line.extend(["", f"Exact report receipt: `{report['receipt_sha256']}`", ""])
    return line


def render_markdown(result):
    lines = [
        "# Offline integer-lot rebalance model",
        "",
        result["scope"],
        "",
        "No actual holdings or broker execution are verified. A model minimum notional and integer lot "
        "are not a real exchange capacity or market fee claim.",
        "",
    ]
    if result["schema"] == "quantai-lot-rebalance-report-v1":
        lines.extend(_one(result))
    elif result["schema"] == "quantai-lot-rebalance-replay-v1":
        for step in result["records"]:
            lines.extend(
                [
                    f"## Rebalance step {step['step']}",
                    f"Explicit previous settlement: {step['settled_previous_minor']}; "
                    f"intervening stipulated mark P&L: {step['intervening_model_mark_pnl_minor']}",
                    "",
                ]
            )
            lines.extend(_one(step["report"]))
    else:
        lines.extend(_one(result["costed"]))
        lines.extend(
            [
                "## Cost comparison",
                "",
                "Fixed-quantity postfill NAV cost removed (minor units): "
                f"{result['exact_postfill_nav_cost_removed_minor']}",
                "",
                f"Fixed-quantity zero-cost ledger feasible: {result['same_quantity_zero_cost_ledger']['feasible']}",
                "",
                f"Zero-cost reoptimization: {result['zero_cost_reoptimization']['status']}",
                "",
            ]
        )
        if result["zero_cost_reoptimization"]["report"] is not None:
            lines.extend(_one(result["zero_cost_reoptimization"]["report"]))
    lines.append(f"Result SHA-256: `{result['receipt_sha256']}`")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--compare-friction", action="store_true")
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    args = p.parse_args(argv)
    try:
        if not args.input.is_file() or args.input.is_symlink() or args.input.stat().st_size > 1024**2:
            raise ValueError("bounded local scenario JSON required")
        result = audit(strict_json(args.input.read_bytes()), compare_friction=args.compare_friction)
        print(
            render_markdown(result)
            if args.format == "markdown"
            else json.dumps(result, indent=2, allow_nan=False)
        )
    except (ValueError, ArithmeticError, TypeError, OverflowError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
