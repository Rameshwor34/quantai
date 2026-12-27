"""TIPS regular-period auction invoice economics, not a real holding return.

31 CFR 356 Appendix B I.B and III.A/B. The frozen inflation base is
separate from the current coupon dated date. CPI inputs are explicitly
supplied historical reference months; no availability or vintage is inferred.
"""
from __future__ import annotations

import calendar
from datetime import date
from fractions import Fraction as F

from quantai.research.fixed_income import _roll
from quantai.research.treasury_coupon import regular_auction_invoice, round_cash, validate_auction_dates


def _month(d: date, delta: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + delta, 12)
    return date(y, m + 1, 1)


def index_round(value: F) -> F:
    """Government index convention: truncate six decimals, then round five."""
    if type(value) is not F or value <= 0:
        raise ValueError("positive exact index value required")
    truncated = F((value * 10**6).numerator // (value * 10**6).denominator, 10**6)
    rounded = round_cash(truncated, 5)
    if rounded <= 0:
        raise ValueError("index rounds to nonpositive value")
    return rounded


def reference_cpi(day: date, monthly: dict[date, F]) -> F:
    """Three-calendar-month CPI-U NSA lag; day-one right weight zero."""
    if type(day) is not date or type(monthly) is not dict:
        raise ValueError("calendar day and explicit monthly reference data required")
    w = F(day.day - 1, calendar.monthrange(day.year, day.month)[1])

    def level(month):
        value = monthly.get(month)
        if type(value) is not F or not 0 < value < 10**6:
            raise ValueError("positive exact CPI month required")
        return value

    left = level(_month(day, -3))
    raw = left if w == 0 else left * (1 - w) + level(_month(day, -2)) * w
    return index_round(raw)


def tips_auction_invoice(*, base_dated: date, accrual_dated: date, auction: date, settlement: date,
                         maturity: date, first_payment: date, original_issue: date | None,
                         reopening: bool, coupon_percent: F, real_yield_percent: F,
                         monthly_cpi: dict[date, F]) -> dict:
    """TIPS regular coupon invoices with full original base and later accrual reset.

    The maturity principal floor is not applied to settlement prices or
    interim accrued interest. No real/nominal rate-curve or CPI forecast claim.
    """
    timing = validate_auction_dates(dated=base_dated, auction=auction, settlement=settlement,
                                    original_issue=original_issue, reopening=reopening)
    if any(type(x) is not date for x in (accrual_dated, maturity, first_payment)):
        raise ValueError("calendar dates required")
    if not reopening and accrual_dated != base_dated:
        raise ValueError("original issue must use its frozen dated date")
    grid = tuple(_roll(base_dated, 6 * k) for k in range(61))
    if maturity not in grid or accrual_dated not in grid:
        raise ValueError("base and accrual must share regular original coupon grid")
    start = grid.index(accrual_dated)
    if start >= grid.index(maturity) or timing["original_issue"] >= grid[1]:
        raise ValueError("unsupported irregular original issue or coupon endpoint")
    if not accrual_dated <= settlement < grid[start + 1] or first_payment != grid[start + 1]:
        raise ValueError("settlement and coupon boundary inconsistent")
    base_ref = reference_cpi(base_dated, monthly_cpi)
    settlement_ref = reference_cpi(settlement, monthly_cpi)
    ratio = index_round(settlement_ref / base_ref)
    real = regular_auction_invoice(dated=accrual_dated, settlement=settlement, maturity=maturity,
                                   first_payment=first_payment, coupon_percent=coupon_percent,
                                   yield_percent=real_yield_percent)
    if tuple(d for d, _, _ in real["flows"]) != grid[start + 1:grid.index(maturity) + 1]:
        raise ValueError("current coupon anchor would drift from original payment grid")
    adjusted_clean = round_cash(real["clean_per100"] * ratio, 6)
    adjusted_accrued = round_cash(real["accrued_per1000"] * ratio, 5)
    return {"base_reference_cpi": base_ref, "settlement_reference_cpi": settlement_ref,
            "index_ratio": ratio, "real_clean_per100": real["clean_per100"],
            "real_accrued_per1000": real["accrued_per1000"],
            "adjusted_clean_per100": adjusted_clean, "adjusted_accrued_per1000": adjusted_accrued,
            "adjusted_dirty_per100": adjusted_clean + adjusted_accrued / 10,
            "current_coupon_period_index": start, "real_invoice": real}
