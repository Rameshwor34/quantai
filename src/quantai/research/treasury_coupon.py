"""Regular fixed-principal Treasury auction invoices; not secondary-market pricing.

31 CFR part 356 Appendix B II.A/D, and I.B.4. This deliberately excludes
stubs, TIPS, FRNs, ex-coupon treatment and business-day adjustments.
"""
from __future__ import annotations

from datetime import date
from fractions import Fraction as F

from quantai.research.fixed_income import _roll


def round_cash(value: F, places: int) -> F:
    """Exact nonnegative half-up decimal rounding."""
    if type(value) is not F or value < 0 or places not in (5, 6, 9):
        raise ValueError("nonnegative rational and supported precision required")
    scaled = value * 10**places + F(1, 2)
    return F(scaled.numerator // scaled.denominator, 10**places)


def validate_auction_dates(*, dated: date, auction: date, settlement: date,
                           original_issue: date | None, reopening: bool) -> dict:
    """Resolve the legal issue date without moving the original coupon anchor.

    A delayed original issue may have positive accrued interest (even if its
    auction occurred after the dated date). On reopening the earlier actual
    original issue must be evidenced separately from that accrual anchor.
    """
    if any(type(x) is not date for x in (dated, auction, settlement)) or type(reopening) is not bool:
        raise ValueError("explicit auction dates and reopening boolean required")
    if dated > settlement or auction >= settlement:
        raise ValueError("inconsistent auction, dated and settlement chronology")
    if reopening:
        if type(original_issue) is not date or not dated <= original_issue < auction:
            raise ValueError("reopening needs earlier evidenced original issue date")
        origin = original_issue
    else:
        if original_issue is not None and (type(original_issue) is not date or original_issue != settlement):
            raise ValueError("original issue must equal settlement for new security")
        origin = settlement
    return {"dated": dated, "original_issue": origin, "settlement": settlement,
            "preissue_accrued_days": (origin - dated).days,
            "postissue_elapsed_days": (settlement - origin).days}


def regular_auction_invoice(*, dated: date, settlement: date, maturity: date,
                            first_payment: date, coupon_percent: F, yield_percent: F) -> dict:
    """Full regular coupons, with original coupon anchor retained on reopening.

    Scope is first regular coupon period only. At settlement, the buyer pays
    accrued interest (rounded per $1,000), then receives full scheduled coupons.
    First fractional discount uses the Treasury simple stub factor, not a
    fractional compound exponent; later periods have standard semiannual PV.
    """
    if any(type(x) is not date for x in (dated, settlement, maturity, first_payment)):
        raise ValueError("dates required")
    if not dated <= settlement < first_payment <= maturity or first_payment != _roll(dated, 6):
        raise ValueError("only first regular coupon period supported")
    if type(coupon_percent) is not F or type(yield_percent) is not F:
        raise ValueError("exact percent inputs required")
    if not 0 < coupon_percent <= 25 or not -10 < yield_percent <= 25:
        raise ValueError("coupon or yield outside bounded domain")
    payments = []
    for index in range(1, 61):
        payment = _roll(dated, 6 * index)
        payments.append(payment)
        if payment >= maturity:
            break
    if payments[-1] != maturity:
        raise ValueError("maturity outside complete regular 30-year grid")
    elapsed = (settlement - dated).days
    full = (first_payment - dated).days
    remaining = F(full - elapsed, full)
    coupon = coupon_percent / 2
    semi = yield_percent / 200
    v = 1 / (1 + semi)
    n = len(payments) - 1
    # Exact coupon accrual, then official $1,000 settlement precision.
    accrued_exact = coupon * F(elapsed, full)
    accrued_per1000 = round_cash(accrued_exact * 10, 5)
    accrued_invoice = accrued_per1000 / 10
    annuity = F(n) if semi == 0 else (1 - v**n) / semi
    pv = (coupon + coupon * annuity + 100 * v**n) / (1 + remaining * semi)
    clean = round_cash(pv - accrued_invoice, 6)
    dirty = clean + accrued_invoice
    if dirty <= 0:
        raise ValueError("nonpositive invoice")
    flows = tuple((d, coupon, F(100) if d == maturity else F(0)) for d in payments)
    return {"full_days": full, "elapsed_days": elapsed, "remaining_fraction": remaining,
            "accrued_exact_per100": accrued_exact, "accrued_per1000": accrued_per1000,
            "accrued_invoice_per100": accrued_invoice, "clean_per100": clean,
            "dirty_per100": dirty, "unrounded_dirty_pv_per100": pv,
            "flows": flows}


def reinvest_to_maturity(invoice: dict, *, nominal_annual_percent: F) -> dict:
    """Hypothetical constant nominal annual rate, compounded semiannually.

    Coupons on each contractual date compound for the remaining *whole*
    coupon periods. Principal is received at maturity only. No market rate,
    actual account, realized return or yield-to-maturity equality is assumed.
    """
    if type(nominal_annual_percent) is not F or not 0 <= nominal_annual_percent <= 25:
        raise ValueError("bounded stipulated nonnegative reinvestment percent required")
    flows = invoice["flows"]
    growth = 1 + nominal_annual_percent / 200
    coupons = sum((c * growth ** (len(flows) - 1 - i)
                   for i, (_, c, _) in enumerate(flows)), F(0))
    principal = sum((p for _, _, p in flows), F(0))
    terminal = coupons + principal
    return {"coupon_terminal_per100": coupons, "principal_per100": principal,
            "terminal_per100": terminal, "terminal_over_dirty_invoice": terminal / invoice["dirty_per100"]}
