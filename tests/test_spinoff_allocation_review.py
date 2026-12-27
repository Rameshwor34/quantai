from datetime import date
from fractions import Fraction as F

import pytest

from quantai.research.spinoff_allocation_review import resolve_fraction, spinoff_allocation


def allocate(**changes):
    # Fictional test terms, unrelated to any issuer.
    args = dict(parent_units=7, child_per_parent=F(1, 3), stated_old_basis=F(1000),
                parent_reference=F("50.00"), child_reference=F("20.01"),
                round_child_reference_cents=False, record_date=date(2020, 4, 1),
                distribution_date=date(2020, 4, 5), regular_trading_date=date(2020, 4, 6),
                valuation_date=date(2020, 4, 6))
    return spinoff_allocation(**(args | changes))


def test_parent_unchanged_and_child_entitlement_exact_but_unsettled():
    x = allocate()
    assert x["parent_units_retained"] == 7
    assert x["child_total_entitlement"] == F(7, 3)
    assert x["child_whole_entitlement"] == 2
    assert x["child_fraction_entitlement"] == F(1, 3)
    assert x["actual_settled_child_units"] is None
    assert x["actual_holding_return"] is None
    assert x["combined_reference_per_old_share"] == F("56.67")


def test_fraction_allocation_conserves_basis_and_separate_cash_receipt():
    x = allocate()
    assert x["parent_basis"] + x["whole_child_basis"] + x["fractional_child_basis"] == 1000
    assert x["basis_residual"] == 0
    assert resolve_fraction(allocation=x, cash_receipt=None)["cash_less_stated_fractional_basis"] is None
    paid = resolve_fraction(allocation=x, cash_receipt=F(7))
    assert paid["cash_less_stated_fractional_basis"] == 7 - x["fractional_child_basis"]
    assert paid["tax_liability"] is None


def test_issuer_rounding_not_economic_valuation():
    raw = allocate(child_reference=F("20.00"))
    rounded = allocate(child_reference=F("20.00"), round_child_reference_cents=True)
    assert raw["combined_reference_per_old_share"] == rounded["combined_reference_per_old_share"]
    assert raw["parent_basis_weight"] != rounded["parent_basis_weight"]
    assert rounded["parent_weight_difference_vs_exact_marks"] != 0


@pytest.mark.parametrize("changes", [
    {"parent_units": 0}, {"child_per_parent": F(0)}, {"stated_old_basis": F(-1)},
    {"parent_reference": F(0)}, {"child_reference": 20.01},
    {"round_child_reference_cents": "yes"}, {"record_date": date(2020, 4, 6)},
    {"regular_trading_date": date(2020, 4, 4)}, {"valuation_date": date(2020, 4, 7)},
    {"round_child_reference_cents": True, "child_reference": F("0.001")},
])
def test_unsupported_scope_rejected(changes):
    with pytest.raises(ValueError):
        allocate(**changes)


def test_whole_entitlement_cannot_get_fraction_payment():
    x = allocate(parent_units=9)
    with pytest.raises(ValueError):
        resolve_fraction(allocation=x, cash_receipt=F(1))


def test_three_actual_documented_examples_and_sequential_scope():
    from scripts.audit_documented_spinoff_allocations import review

    a = review()
    assert a["issuer_display_checks"] == 18
    assert a["actual_flagged_return_status"] == "quarantined"
    assert not a["actual_vendor_interval_reconstructed"]
    assert a["fictional_sequential_GE_lot"]["rounded_display_sum_less_exact"] == "-1/100"
    assert a["fictional_sequential_GE_lot"]["actual_tax_lot"] is None
