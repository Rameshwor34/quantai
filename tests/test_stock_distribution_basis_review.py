from datetime import date
from fractions import Fraction as F

import pytest

from quantai.research.stock_distribution_basis_review import (
    compare_wrong_reallocation,
    stock_distribution_review,
)


def distribute(**changes):
    # Fictional declaration; distinct basis and economic mark prove separation.
    args = dict(eligible_parent_units=7, child_per_parent=F(1, 3), stated_parent_basis=F(100),
                child_reference=F(20), classification="issuer_declared_income_new_basis",
                issuer_income_basis_per_child=F(18), record_date=date(2020, 1, 1),
                distribution_date=date(2020, 1, 3), valuation_date=date(2020, 1, 3))
    return stock_distribution_review(**(args | changes))


def test_new_basis_increases_total_without_reducing_parent():
    r = distribute()
    assert r["conditional_parent_units_retained"] == 7
    assert r["child_total_entitlement"] == F(7, 3)
    assert r["child_whole_entitlement"] == 2 and r["child_fraction_entitlement"] == F(1, 3)
    assert r["economic_reference_value"] == F(140, 3)
    assert r["conditional_parent_basis_after"] == 100
    assert r["conditional_whole_child_basis"] == 36
    assert r["conditional_fractional_child_basis"] == 6
    assert r["conditional_child_basis"] == 42
    assert r["conditional_total_basis_after"] == 142
    assert r["actual_cash_in_lieu"] is None and r["actual_taxable_income"] is None
    assert r["actual_stock_settlement"] is None and r["actual_tax_liability"] is None


def test_unknown_classification_withholds_both_basis_values():
    r = distribute(classification="unknown", issuer_income_basis_per_child=None)
    assert r["economic_reference_value"] == F(140, 3)
    assert r["conditional_parent_basis_after"] is None
    assert r["conditional_child_basis"] is None
    with pytest.raises(ValueError):
        compare_wrong_reallocation(review=r, stated_parent_basis=F(100), parent_reference=None)


def test_actual_mark_separation_even_if_missing_market_reference():
    r = distribute(child_reference=None)
    assert r["economic_reference_value"] is None
    assert r["conditional_child_basis"] == 42
    assert r["actual_return"] is None


def test_wrong_basis_conservation_does_not_need_parent_market_mark():
    r = distribute()
    bad = compare_wrong_reallocation(review=r, stated_parent_basis=F(100), parent_reference=None)
    assert bad["counterfactual_total_understatement"] == 42
    assert bad["counterfactual_parent_basis"] is None
    assert bad["counterfactual_child_basis"] is None
    actual_hypothetical = compare_wrong_reallocation(review=r, stated_parent_basis=F(100), parent_reference=F(10))
    assert actual_hypothetical["counterfactual_parent_basis"] == 60
    assert actual_hypothetical["counterfactual_child_basis"] == 40
    assert r["conditional_parent_basis_after"] == 100


@pytest.mark.parametrize("change", [
    {"eligible_parent_units": 0}, {"child_per_parent": F(0)}, {"child_per_parent": .3},
    {"stated_parent_basis": F(-1)}, {"child_reference": F(0)}, {"classification": "spin_off"},
    {"classification": "unknown"}, {"issuer_income_basis_per_child": None},
    {"record_date": date(2020, 1, 4)}, {"valuation_date": date(2020, 1, 2)},
])
def test_invalid_or_unclassified_basis_refused(change):
    with pytest.raises(ValueError):
        distribute(**change)


def test_wabtec_actual_declarations_but_no_actual_account_tax_return():
    from scripts.audit_wabtec_stock_distribution import review

    r = review()
    assert F(r["reference_value_per_old_share"]) == F("0.41926026")
    assert r["conditional_only"][2]["child_whole_entitlement"] == 0
    assert r["conditional_only"][3]["child_whole_entitlement"] == 1
    assert r["actual_parent_market_mark"] is None
    assert r["corporate_cash_not_shareholder_entitlement"]
    assert r["conditional_only"][-1]["actual_taxable_income"] is None
