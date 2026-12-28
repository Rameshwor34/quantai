"""Fixed public 2025 CFR schedule; synthetic rule-specific collateral witnesses."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.uncleared_swap_collateral_schedule import (  # noqa: E402
    Collateral,
    Terms,
    pool_review,
    value_asset,
)


def review():
    debt = Collateral("GOVT","government_debt","EUR",10000000,True,True,maturity_band="one_to_five")
    corp = Collateral("CORP","corporate_debt","EUR",10000000,True,True,maturity_band="gt_5")
    eur = Collateral("EUR-CASH","cash","EUR",10000000,True,immediately_available_cash=True,
                     major_currency_attested=True)
    usd = Collateral("USD-CASH","cash","USD",1000000,True,immediately_available_cash=True)
    im = Terms("initial","financial_end_user","USD",True,single_designation_attested=False)
    termination = Terms("initial","financial_end_user","USD",True,"EUR",True)
    vm = Terms("variation","financial_end_user","USD",True)
    vm_swap = Terms("variation","swap_entity","USD",True)
    cases = [
        ("IM foreign eligible government debt", im, debt, Decimal("10")),
        ("IM foreign eligible corporate debt", im, corp, Decimal("16")),
        ("IM attested single termination currency government debt", termination, debt, Decimal("2")),
        ("IM eligible other major currency cash", im, eur, Decimal("8")),
        ("VM eligible major currency cash from financial end user", vm, eur, Decimal("0")),
        ("VM noncash from financial end user", vm, debt, Decimal("10")),
        ("VM eligible major currency cash from swap entity", vm_swap, eur, Decimal("0")),
    ]
    comparisons = []
    for label, terms, asset, haircut_percent in cases:
        r = value_asset(terms,asset)
        exact = Decimal(asset.settlement_value_minor) * (1 - haircut_percent/100)
        assert Fraction(r["recognized_value_minor_exact"]) == Fraction(exact)
        assert r["total_additive_haircut_bps"] == haircut_percent*100
        comparisons.append({"fictional_case":label,"result":r})
    excluded = value_asset(vm_swap,debt)
    unresolved = value_asset(Terms("initial","financial_end_user","USD",True),debt)
    assert excluded["recognized_value_minor_exact"] == "0" and unresolved["recognized_value_minor_exact"] is None
    pool = pool_review(im,(debt,usd),11000000,scope_complete=True)
    assert pool["complete_recognized_value_minor_exact"] == "10000000"
    assert pool["conditional_recognized_shortfall_minor_exact"] == "1000000"
    wrong_multiplicative = Decimal(10000000)*Decimal(".98")*Decimal(".92")
    return {"scope":"dated public 2025 standardized haircut schedule and fictional already-translated values",
            "comparisons": comparisons,"independent_decimal_checks":14,
            "noncash_vm_swap_entity":excluded,"unknown_initial_termination_agreement":unresolved,
            "single_pool":pool,"incorrect_multiplicative_credit_minor_exact":str(wrong_multiplicative),
            "incorrect_multiplicative_overstatement_minor_exact":str(wrong_multiplicative - Decimal(9000000)),
            "actual_account_agreement_or_eligibility":None,"actual_legal_compliance":None}


if __name__ == "__main__":
    print(json.dumps(review(),sort_keys=True,separators=(",", ":"),allow_nan=False))
