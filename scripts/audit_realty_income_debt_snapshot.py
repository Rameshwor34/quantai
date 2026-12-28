"""Isolated issuer facts, historical disclosure reconciliation, no trading advice."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research.reit_debt_snapshot_review import (  # noqa: E402
    ALL_VARIABLE,
    BASIS,
    FACILITY_ONLY,
    UNIT,
    DebtSnapshot,
    compare,
    filing_label_status,
    review,
)


def snapshots():
    # Annual Item 7A factual totals and EDGAR filing/accepted labels, not raw market data.
    rows = (
        (2022, "2023-02-22", "2023-02-22 16:07:07", "15206.5", "2729.0", "13583.2", "2729.0",
         FACILITY_ONLY, "2027.2", "20.3"),
        (2023, "2024-02-21", "2024-02-21 16:16:06", "20216.5", "1264.4", "19250.2", "1264.3",
         ALL_VARIABLE, "1264.4", "12.6"),
        (2024, "2025-02-25", "2025-02-25 16:09:40", "25380.6", "1130.2", "24034.1", "1130.2",
         ALL_VARIABLE, "1130.2", "11.3"),
        (2025, "2026-02-25", "2026-02-24 17:44:51", "27092.7", "2023.4", "26396.1", "2023.4",
         ALL_VARIABLE, "2023.4", "20.2"),
    )
    return [DebtSnapshot("CIK-726728", date(y,12,31), date.fromisoformat(f),
                         datetime.fromisoformat(a), UNIT, BASIS, *values)
            for y,f,a,*values in rows]


def audit():
    records = snapshots()
    results = []
    checks = 0
    for s in records:
        for bp in (-200,-100,-50,-25,0,25,50,100,200):
            r = review(s, shock_bp=bp)
            # Separate Decimal arithmetic oracle, no reuse of model formula outputs.
            d = Decimal
            exposure, fixed, variable = map(d, (s.sensitivity_principal,s.fixed_principal,s.variable_principal))
            scale = d(bp)/d(10000)
            for key, expected in (
                ("conditional_narrative_scope_cost_change",exposure*scale),
                ("conditional_all_effective_variable_cost_change",variable*scale),
                ("incorrect_all_principal_cost_change",(fixed+variable)*scale),
                ("incorrect_minus_all_variable_cost_change",fixed*scale),
                ("narrative_100bp_expected_rounded",(exposure/d(100)).quantize(d(".1"),rounding=ROUND_HALF_UP)),
                ("total_fair_minus_principal",d(s.fixed_fair_value)+d(s.variable_fair_value)-fixed-variable),
            ):
                assert Fraction(r[key]) == Fraction(expected)
                checks += 1
            assert r["narrative_100bp_matches"]
            results.append(r)
    comparisons = [compare(a,b) for a,b in zip(records,records[1:])]
    assert comparisons[0]["reported_100bp_cost_change"] is None
    assert Fraction(comparisons[-1]["conditional_all_variable_100bp_sensitivity_change"]) == Fraction("8.932")
    # Separately disclosed amounts, narrow component checks not copied tables.
    assert Decimal("2027.2")+Decimal("701.8") == Decimal(records[0].variable_principal)
    assert Decimal("764.4")+Decimal("500.0") == Decimal(records[1].variable_principal)
    assert Decimal("67.3")+Decimal("1062.9") == Decimal(records[2].variable_principal)
    assert Decimal("1324.6")+Decimal("182.0")+Decimal("516.8") == Decimal(records[3].variable_principal)
    assert Decimal("1711.0")+Decimal("37.9")+Decimal("25343.8") == Decimal(records[3].fixed_principal)
    return {
        "scope":"retrospective_issuer_documentary_facts_and_conditional_constant_exposure_shocks",
        "distinct_year_end_snapshots":len(records), "independent_decimal_checks":checks,
        "separately_displayed_component_checks":5, "shock_results":results,
        "adjacent_comparisons":comparisons,
        "filing_label_checks":[filing_label_status(s,s.acceptance_label.date()) for s in records],
        "actual_realized_interest_cost_or_equity_return":None,
    }


if __name__ == "__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
