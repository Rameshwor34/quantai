"""Stock distribution facts versus stated basis classification.

This narrowly models a declared income/new-basis stock distribution, not tax
advice, actual taxable income, an entitlement ledger, or realized return.
A positive child value alone cannot identify its basis treatment.
"""
from __future__ import annotations

from datetime import date
from fractions import Fraction as F


def stock_distribution_review(*, eligible_parent_units: int, child_per_parent: F,
                              stated_parent_basis: F, child_reference: F | None,
                              classification: str, issuer_income_basis_per_child: F | None,
                              record_date: date, distribution_date: date, valuation_date: date) -> dict:
    """Retain parent units; distinguish entitlement, reference value and basis.

    For an explicit income/new-basis declaration, the supplied basis amount
    is per child share and does not reduce the stated old parent basis.
    For unknown classification withhold both basis allocations. Relative-value
    redistribution must go through the separate spin-off model; never infer
    it from the presentation of a spin-off or receipt of child stock.
    """
    if type(eligible_parent_units) is not int or not 1 <= eligible_parent_units <= 10**8:
        raise ValueError("bounded illustrative eligible units required")
    if type(child_per_parent) is not F or not 0 < child_per_parent <= 100:
        raise ValueError("positive exact declared child ratio required")
    if type(stated_parent_basis) is not F or stated_parent_basis < 0:
        raise ValueError("stated parent basis must be nonnegative and exact")
    if child_reference is not None and (type(child_reference) is not F or child_reference <= 0):
        raise ValueError("positive exact separately stated child reference required")
    if classification not in ("issuer_declared_income_new_basis", "unknown"):
        raise ValueError("unknown or explicit income/new-basis classification required")
    if any(type(x) is not date for x in (record_date, distribution_date, valuation_date)):
        raise ValueError("calendar date labels required")
    if record_date > distribution_date or valuation_date != distribution_date:
        raise ValueError("reference date must equal declared distribution date")
    child = eligible_parent_units * child_per_parent
    whole = child.numerator // child.denominator
    fraction = child - whole
    economic_reference = None if child_reference is None else child * child_reference
    if classification == "unknown":
        if issuer_income_basis_per_child is not None:
            raise ValueError("unknown classification cannot establish new basis")
        parent_basis = whole_basis = fractional_basis = child_basis = measure = None
    else:
        if type(issuer_income_basis_per_child) is not F or issuer_income_basis_per_child <= 0:
            raise ValueError("separate issuer-stated new basis per child is required")
        parent_basis = stated_parent_basis
        whole_basis = whole * issuer_income_basis_per_child
        fractional_basis = fraction * issuer_income_basis_per_child
        child_basis = whole_basis + fractional_basis
        measure = child_basis
    return {"conditional_parent_units_retained": eligible_parent_units, "child_total_entitlement": child,
            "child_whole_entitlement": whole, "child_fraction_entitlement": fraction,
            "economic_reference_value": economic_reference,
            "issuer_income_measure_under_declared_assumptions": measure,
            "conditional_parent_basis_after": parent_basis, "conditional_child_basis": child_basis,
            "conditional_whole_child_basis": whole_basis, "conditional_fractional_child_basis": fractional_basis,
            "conditional_total_basis_after": None if parent_basis is None else parent_basis + child_basis,
            "actual_cash_in_lieu": None, "actual_stock_settlement": None,
            "actual_taxable_income": None, "actual_tax_liability": None, "actual_return": None}


def compare_wrong_reallocation(*, review: dict, stated_parent_basis: F, parent_reference: F | None) -> dict:
    """Counterfactual incorrect conservation rule on an explicit new-basis event.

    Without parent reference, the split is not computable even counterfactually.
    The total-basis understatement is known because incorrect conservation
    would leave total unchanged, regardless of its arbitrary allocation.
    """
    if type(stated_parent_basis) is not F or stated_parent_basis < 0:
        raise ValueError("stated parent basis required")
    actual_model_total = review["conditional_total_basis_after"]
    if actual_model_total is None:
        raise ValueError("explicit basis classification required")
    wrong_parent = wrong_child = None
    if parent_reference is not None:
        if type(parent_reference) is not F or parent_reference <= 0 or review["economic_reference_value"] is None:
            raise ValueError("explicit positive hypothetical parent and child reference required")
        parent_value = parent_reference * review["conditional_parent_units_retained"]
        child_value = review["economic_reference_value"]
        wrong_parent = stated_parent_basis * parent_value / (parent_value + child_value)
        wrong_child = stated_parent_basis - wrong_parent
    return {"counterfactual_total_basis_under_conservation": stated_parent_basis,
            "counterfactual_total_understatement": actual_model_total - stated_parent_basis,
            "counterfactual_parent_basis": wrong_parent, "counterfactual_child_basis": wrong_child,
            "actual_tax_liability": None}
