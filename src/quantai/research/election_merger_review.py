"""Documentary aggregate election-merger and conditional consideration math.

No price history construction, broker allocation, entitlement settlement,
or live trading. Published aggregate election count/factor may be approximate.
"""
from __future__ import annotations

from fractions import Fraction as F


def aggregate_cash_election(*, requested_approx: int, accepted: int, cash_per_share: F,
                            reported_approx_fraction: F, aggregate_payable: F) -> dict:
    if type(requested_approx) is not int or type(accepted) is not int or not 0 < accepted <= requested_approx:
        raise ValueError("positive approximate requested count and supported accepted count required")
    if any(type(x) is not F for x in (cash_per_share, reported_approx_fraction, aggregate_payable)):
        raise ValueError("exact rational monetary amounts and reported fraction required")
    if not 0 < reported_approx_fraction <= 1 or not 0 < cash_per_share <= 10**6:
        raise ValueError("cash terms out of range")
    expected = accepted * cash_per_share
    if aggregate_payable != expected:
        raise ValueError("accepted share count and reported aggregate payable disagree")
    return {"accepted_cash_count": accepted, "requested_approx": requested_approx,
            "approx_requested_less_accepted": requested_approx - accepted,
            "arithmetic_fraction_from_approx_count": F(accepted, requested_approx),
            "published_approx_fraction": reported_approx_fraction,
            "published_fraction_times_approx_count_less_accepted": requested_approx * reported_approx_fraction - accepted,
            "aggregate_payable": expected, "oversubscribed": accepted < requested_approx,
            "account_allocation_certified": False, "actual_account_settlement": None}


def approximate_consideration(*, cash_per_old_share: F, successor_share_ratio: F,
                              election: str, cash_fraction: F | None,
                              successor_mark: F | None) -> dict:
    """Per old share, a conditional fractional allocation, never a share rounder.

    Cash election fraction is supplied explicitly (e.g. declared approximate
    aggregate proration). No actual account units, rounding, cash-in-lieu,
    acceptance, settlement date or returns are inferred from the fraction.
    """
    if any(type(x) is not F or not 0 < x <= 10**6 for x in (cash_per_old_share, successor_share_ratio)):
        raise ValueError("positive exact cash and successor ratio required")
    if successor_mark is not None and (type(successor_mark) is not F or successor_mark < 0):
        raise ValueError("explicit nonnegative hypothetical successor mark required")
    if election not in ("cash", "stock", "no_election", "unknown"):
        raise ValueError("explicit election status required")
    if election == "unknown":
        if cash_fraction is not None:
            raise ValueError("unknown election cannot identify a cash allocation")
        return {"cash_entitlement_per_old_share": None, "successor_entitlement_per_old_share": None,
                "conditional_value_per_old_share": None, "actual_account_settlement": None}
    if election == "cash":
        if type(cash_fraction) is not F or not 0 <= cash_fraction <= 1:
            raise ValueError("cash election requires explicit accepted fraction")
        fraction = cash_fraction
    else:
        if cash_fraction is not None:
            raise ValueError("stock/default cannot assume a cash fraction")
        fraction = F(0)
    cash = cash_per_old_share * fraction
    stock = successor_share_ratio * (1 - fraction)
    value = cash + stock * successor_mark if successor_mark is not None else (cash if stock == 0 else None)
    return {"cash_entitlement_per_old_share": cash,
            "successor_entitlement_per_old_share": stock,
            "conditional_value_per_old_share": value,
            "settled_cash": None, "settled_successor_shares": None,
            "actual_account_settlement": None}


def conditional_excluded_weight(*, old_reference_price: F, conditional_entitlement_value: F,
                                opening_weight: F) -> dict:
    """An illustrative opening-NAV contribution, not actual historical weight."""
    if type(old_reference_price) is not F or old_reference_price <= 0:
        raise ValueError("positive independently stated reference price required")
    if type(conditional_entitlement_value) is not F or conditional_entitlement_value < 0:
        raise ValueError("explicit nonnegative conditional value required")
    if type(opening_weight) is not F or not 0 <= opening_weight <= 1:
        raise ValueError("explicit hypothetical long-only opening weight required")
    gross = conditional_entitlement_value / old_reference_price - 1
    return {"conditional_gross_valuation_change": gross, "stipulated_opening_weight": opening_weight,
            "conditional_opening_nav_contribution": opening_weight * gross,
            "actual_opening_weight": None, "actual_realized_return": None}
