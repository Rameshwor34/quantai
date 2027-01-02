"""Reconcile publicly disclosed historical GE/Wabtec stock distribution facts.

Manual factual review of issuer declarations (see accompanying report).
No source download, trading or tax calculation.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.stock_distribution_basis_review import (  # noqa: E402
    compare_wrong_reallocation,
    stock_distribution_review,
)


def review():
    # Joint 2019 modified terms and GE/independent Wabtec shareholder FAQs.
    # The Wabtec closing reference is also described as child basis per
    # share; GE parent basis unchanged under the stated illustration.
    ratio = F("0.005371")
    child = F("78.06")
    cases = []
    for n in (1, 100, 186, 187, 1000):
        basis = F(n * 10)  # fictional $10 old basis per GE share
        args = dict(eligible_parent_units=n, child_per_parent=ratio, stated_parent_basis=basis,
                    child_reference=child, classification="issuer_declared_income_new_basis",
                    issuer_income_basis_per_child=child, record_date=date(2019, 2, 14),
                    distribution_date=date(2019, 2, 25), valuation_date=date(2019, 2, 25))
        x = stock_distribution_review(**args)
        wrong = compare_wrong_reallocation(review=x, stated_parent_basis=basis, parent_reference=None)
        # Independent direct decimal unit multiplication and new-basis sum.
        units = Decimal(n) * Decimal("0.005371")
        measure = units * Decimal("78.06")
        if (F(units) != x["child_total_entitlement"] or F(measure) != x["conditional_child_basis"]
                or F(measure + n * 10) != x["conditional_total_basis_after"]):
            raise ArithmeticError("independent issuer-term arithmetic mismatch")
        cases.append({k: str(v) if type(v) is F else v for k, v in (x | wrong).items()})
    untouched = stock_distribution_review(**(args | {"classification": "unknown", "issuer_income_basis_per_child": None}))
    # Fully diluted ownership described by both issuer closing releases:
    # GE stockholders 24.3%, GE corporate stake 24.9%, old WAB 50.8%.
    ownership_total = F("24.3") + F("24.9") + F("50.8")
    if ownership_total != 100 or untouched["conditional_total_basis_after"] is not None:
        raise ValueError("stated rounded ownership or unknown basis guard mismatch")
    return {"scope": "issuer documentary facts and hypothetical eligible quantities, not individual tax advice",
            "record_date": "2019-02-14", "distribution_date": "2019-02-25",
            "parent": "GE", "child": "WAB", "issuer_child_ratio": str(ratio),
            "issuer_child_reference_and_stated_new_basis": str(child),
            "reference_value_per_old_share": str(ratio * child),
            "case_count": len(cases), "independent_decimal_checks": len(cases) * 3,
            "unknown_classification_withholds_basis": True, "corporate_ownership_percent_sum": str(ownership_total),
            "corporate_cash_not_shareholder_entitlement": True,
            "initial_announcement": {"date": "2018-05-21", "stated_tax_character": "expected_tax_free"},
            "revised_announcement": {"date": "2019-01-25", "stated_tax_character": "taxable_dividend"},
            "final_basis_recognition": "retrospective_issuer_statement_not_historical_receipt",
            "actual_source_receipt_clock": None, "actual_parent_market_mark": None,
            "conditional_only": cases}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
