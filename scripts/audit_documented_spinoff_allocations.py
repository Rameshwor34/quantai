"""Recompute three actual issuer Form 8937 illustrative allocations.

Manually reviewed source facts only; sources and remaining gaps documented
in reports/financial_documented_spinoff_allocation_review.md. No fetching,
tax advice, actual account data, or reconstruction of historic returns.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.spinoff_allocation_review import (  # noqa: E402
    resolve_fraction,
    round_nonnegative,
    spinoff_allocation,
)

# Published illustrative inputs, not account holdings or a data vendor feed.
CASES = (
    ("DHR", "FTV", "2016-06-15", "2016-07-02", "2016-07-05", 105, "1/2", "3150",
     "78.94", "49.11", True, 4, "76.2705", "23.7295", "2402.52", "747.48", "7.12", "740.36"),
    ("GE", "GEHC", "2022-12-16", "2023-01-03", "2023-01-04", 1200, "1/3", "12000",
     "68.41", "54.13", False, 2, "79.13", "20.87", "9495.53", "2504.47", "0", "2504.47"),
    ("GE", "GEV", "2024-03-19", "2024-04-02", "2024-04-02", 1200, "1/4", "12000",
     "140.53", "142.85", False, 2, "79.74", "20.26", "9568.41", "2431.59", "0", "2431.59"),
)


def _one(case, override_basis=None):
    parent, child, record, dist, trade, units, ratio, basis, p, c, rounding, precision, *observed = case
    old_basis = F(basis) if override_basis is None else override_basis
    args = dict(parent_units=units, child_per_parent=F(ratio), stated_old_basis=old_basis,
                parent_reference=F(p), child_reference=F(c), round_child_reference_cents=rounding,
                record_date=date.fromisoformat(record), distribution_date=date.fromisoformat(dist),
                regular_trading_date=date.fromisoformat(trade), valuation_date=date.fromisoformat(trade))
    row = spinoff_allocation(**args)
    if override_basis is None:
        # Compare independently with issuer's published display values.
        expect = tuple(map(F, observed))
        actual = (round_nonnegative(row["parent_basis_weight"] * 100, precision),
                  round_nonnegative(row["child_basis_weight"] * 100, precision),
                  *(round_nonnegative(row[k], 2) for k in (
                      "parent_basis", "child_basis", "fractional_child_basis", "whole_child_basis")))
        if actual != expect:
            raise ValueError("model does not reconcile the manually checked issuer example")
        # Independent Decimal calculation, including the explicit DHR
        # illustration's prior rounding of child value per old share.
        with localcontext() as ctx:
            ctx.prec = 65
            child_units = Decimal(units) * Decimal(F(ratio).numerator) / Decimal(F(ratio).denominator)
            sub = Decimal(c) * child_units / units
            if rounding:
                sub = sub.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            weight = Decimal(p) / (Decimal(p) + sub)
            parent_basis = Decimal(basis) * weight
            child_basis = Decimal(basis) - parent_basis
            fraction_basis = child_basis * (child_units - int(child_units)) / child_units
            oracle = tuple(map(F, (
                (weight * 100).quantize(Decimal(10) ** -precision, rounding=ROUND_HALF_UP),
                ((1 - weight) * 100).quantize(Decimal(10) ** -precision, rounding=ROUND_HALF_UP),
                *(x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP) for x in
                  (parent_basis, child_basis, fraction_basis, child_basis - fraction_basis)))))
            if oracle != actual:
                raise ArithmeticError("Decimal oracle differs from exact Fraction display")
    if row["basis_residual"] or resolve_fraction(allocation=row, cash_receipt=None)["source_cash_receipt"] is not None:
        raise ValueError("basis conservation or fractional settlement boundary violated")
    return row


def review():
    rows = []
    for case in CASES:
        row = _one(case)
        rows.append({"parent": case[0], "child": case[1], "record_date": case[2],
                     "distribution_date": case[3], "regular_trading_date": case[4],
                     "all_six_issuer_display_checks_match": True,
                     **{k: str(v) if type(v) is F else v for k, v in row.items()}})
    # Different from two independent issuer examples: hypothetical same
    # 1200 GE lot with no intervening trades or basis events, unrounded
    # 2023 GE retained basis feeds 2024, never original basis again.
    hc = _one(CASES[1])
    gev = _one(CASES[2], override_basis=hc["parent_basis"])
    if hc["child_basis"] + gev["parent_basis"] + gev["child_basis"] != F(12000):
        raise ArithmeticError("sequential basis conservation failed")
    rounded_sum = sum(round_nonnegative(v, 2) for v in (gev["parent_basis"], hc["child_basis"], gev["child_basis"]))
    return {"scope": "issuer illustrative reference arithmetic, no actual investor tax or return",
            "case_count": len(rows), "issuer_display_checks": 6 * len(rows), "rows": rows,
            "named_repo_conflict": "DHR 2016-07-05",
            "documentary_event_identified": True, "actual_vendor_interval_reconstructed": False,
            "actual_market_receipt_clock": None, "actual_flagged_return_status": "quarantined",
            "fictional_sequential_GE_lot": {"GE_units": 1200, "GEHC_units": 400, "GEV_units": 300,
                "GE_basis": str(round_nonnegative(gev["parent_basis"], 2)),
                "GEHC_basis": str(round_nonnegative(hc["child_basis"], 2)),
                "GEV_basis": str(round_nonnegative(gev["child_basis"], 2)),
                "exact_aggregate_basis": "12000", "rounded_display_sum_less_exact": str(rounded_sum - 12000),
                "actual_tax_lot": None}}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
