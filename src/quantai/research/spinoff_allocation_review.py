"""Documentary spin-off quantities and stipulated relative-value basis allocation.

This is arithmetic for published illustrative examples, not tax advice,
a market data adapter, actual account settlement, or reconstructed daily return.
"""
from __future__ import annotations

from datetime import date
from fractions import Fraction as F


def round_nonnegative(value: F, places: int) -> F:
    if type(value) is not F or value < 0 or places not in (2, 4):
        raise ValueError("nonnegative rational display precision required")
    x = value * 10**places + F(1, 2)
    return F(x.numerator // x.denominator, 10**places)


def spinoff_allocation(*, parent_units: int, child_per_parent: F, stated_old_basis: F,
                       parent_reference: F, child_reference: F, round_child_reference_cents: bool,
                       record_date: date, distribution_date: date, regular_trading_date: date,
                       valuation_date: date) -> dict:
    """One eligible illustrative block, parent units retained.

    Actual entitlement eligibility and broker settlement are external.
    Use exact relative values except where an issuer explicitly illustrates
    the child value per parent rounded to cents before basis allocation.
    That convention is for basis illustration, not an economic price fill.
    """
    if type(parent_units) is not int or not 1 <= parent_units <= 10**8:
        raise ValueError("positive bounded illustrative parent units required")
    if any(type(x) is not F for x in (child_per_parent, stated_old_basis, parent_reference, child_reference)):
        raise ValueError("explicit exact rational ratio, basis and reference marks required")
    if not 0 < child_per_parent <= 100 or stated_old_basis < 0 or min(parent_reference, child_reference) <= 0:
        raise ValueError("invalid relative-value allocation inputs")
    if type(round_child_reference_cents) is not bool:
        raise ValueError("explicit issuer illustration rounding choice required")
    if any(type(x) is not date for x in (record_date, distribution_date, regular_trading_date, valuation_date)):
        raise ValueError("exact record/distribution/trading/valuation date labels required")
    if not record_date <= distribution_date <= regular_trading_date or regular_trading_date != valuation_date:
        raise ValueError("regular post-distribution reference date must match valuation date")
    child_units = parent_units * child_per_parent
    child_whole = child_units.numerator // child_units.denominator
    child_fraction = child_units - child_whole
    raw_child_reference = child_per_parent * child_reference
    basis_child_reference = (round_nonnegative(raw_child_reference, 2) if round_child_reference_cents
                             else raw_child_reference)
    if basis_child_reference <= 0:
        raise ValueError("rounded reference would erase a positive entitlement")
    basis_parent_weight = parent_reference / (parent_reference + basis_child_reference)
    basis_child_weight = 1 - basis_parent_weight
    parent_basis = stated_old_basis * basis_parent_weight
    child_basis = stated_old_basis * basis_child_weight
    fraction_basis = child_basis * child_fraction / child_units
    whole_child_basis = child_basis - fraction_basis
    raw_parent_weight = parent_reference / (parent_reference + raw_child_reference)
    return {"parent_units_retained": parent_units, "child_total_entitlement": child_units,
            "child_whole_entitlement": child_whole, "child_fraction_entitlement": child_fraction,
            "parent_reference_per_old_share": parent_reference,
            "child_reference_per_old_share": raw_child_reference,
            "combined_reference_per_old_share": parent_reference + raw_child_reference,
            "combined_reference_position_value": parent_units * (parent_reference + raw_child_reference),
            "parent_only_reference_position_value": parent_units * parent_reference,
            "basis_child_reference_per_old_share": basis_child_reference,
            "parent_basis_weight": basis_parent_weight, "child_basis_weight": basis_child_weight,
            "parent_weight_difference_vs_exact_marks": basis_parent_weight - raw_parent_weight,
            "parent_basis": parent_basis, "child_basis": child_basis,
            "whole_child_basis": whole_child_basis, "fractional_child_basis": fraction_basis,
            "basis_residual": stated_old_basis - parent_basis - whole_child_basis - fraction_basis,
            "actual_eligible_units": None, "actual_cash_in_lieu": None, "actual_settled_child_units": None,
            "actual_holding_return": None, "actual_pre_distribution_comparable_price": None}


def resolve_fraction(*, allocation: dict, cash_receipt: F | None) -> dict:
    """No cash-in-lieu inference from market reference or basis fraction.

    A caller-supplied observed cash receipt enables an arithmetic difference
    only, not actual tax treatment or tax liability.
    """
    fraction = allocation["child_fraction_entitlement"]
    basis = allocation["fractional_child_basis"]
    if cash_receipt is not None and (type(cash_receipt) is not F or cash_receipt < 0 or fraction == 0):
        raise ValueError("explicit nonnegative cash receipt needs fractional entitlement")
    return {"fractional_entitlement": fraction, "fractional_basis": basis,
            "source_cash_receipt": cash_receipt,
            "cash_less_stated_fractional_basis": None if cash_receipt is None else cash_receipt - basis,
            "tax_liability": None}
