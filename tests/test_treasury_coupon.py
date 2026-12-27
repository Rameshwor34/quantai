from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F

import pytest

from quantai.research.treasury_coupon import regular_auction_invoice, reinvest_to_maturity, round_cash


def invoice(**changes):
    """Invented regular security, no native historical row."""
    args = dict(dated=date(2020, 2, 29), settlement=date(2020, 4, 30),
                first_payment=date(2020, 8, 31), maturity=date(2023, 2, 28),
                coupon_percent=F(5), yield_percent=F(4))
    return regular_auction_invoice(**(args | changes))


def test_rounding_exact_ties():
    assert round_cash(F("0.000005"), 5) == F("0.00001")
    assert round_cash(F("9.9999994"), 6) == F("9.999999")
    with pytest.raises(ValueError):
        round_cash(-F(1), 5)


def test_regular_eom_calendar_and_principal():
    v = invoice()
    assert v["full_days"] == 184
    assert v["elapsed_days"] == 61
    assert v["accrued_exact_per100"] == F(5, 2) * F(61, 184)
    assert v["accrued_invoice_per100"] == v["accrued_per1000"] / 10
    assert v["dirty_per100"] == v["clean_per100"] + v["accrued_invoice_per100"]
    assert [d for d, _, _ in v["flows"]] == [date(2020, 8, 31), date(2021, 2, 28),
        date(2021, 8, 31), date(2022, 2, 28), date(2022, 8, 31), date(2023, 2, 28)]
    assert sum(p for _, _, p in v["flows"]) == 100


@pytest.mark.parametrize("annual", [F(0), F(4), F(-1), F(12)])
def test_decimal_direct_sum_independence(annual):
    v = invoice(yield_percent=annual)
    with localcontext() as c:
        c.prec = 70
        d = Decimal
        rate = d(annual.numerator) / d(annual.denominator) / 200
        accrued = (d("25") * 61 / 184).quantize(d("0.00001"), rounding=ROUND_HALF_UP) / 10
        pv = sum((d("2.5") + (100 if i == 5 else 0)) /
                 ((1 + d(123)/184 * rate) * (1 + rate)**i) for i in range(6))
        assert F((pv-accrued).quantize(d("0.000001"), rounding=ROUND_HALF_UP)) == v["clean_per100"]


def test_full_regular_zero_yield_and_par():
    dated = date(2020, 2, 29)
    v = invoice(settlement=dated, yield_percent=F(5))
    assert v["clean_per100"] == v["dirty_per100"] == 100
    assert v["accrued_per1000"] == 0
    z = invoice(settlement=dated, yield_percent=F(0))
    assert z["clean_per100"] == 115


def test_regular_reopening_uses_simple_fractional_discount_not_fractional_power():
    v = invoice()
    frac = float(v["remaining_fraction"])
    compounded = sum((float(c+p))/(1.02 ** (frac+i)) for i, (_, c, p) in enumerate(v["flows"]))
    assert abs(compounded-float(v["unrounded_dirty_pv_per100"])) > .0001


@pytest.mark.parametrize("change", [
    {"first_payment": date(2020, 9, 1)}, {"settlement": date(2020, 8, 31)},
    {"maturity": date(2023, 3, 1)}, {"maturity": date(2051, 2, 28)},
    {"coupon_percent": 5.0}, {"yield_percent": F(-10)}, {"coupon_percent": F(0)},
    {"settlement": date(2019, 12, 31)}, {"dated": "2020-02-29"},
])
def test_invalid_domain(change):
    with pytest.raises(ValueError):
        invoice(**change)


def test_reinvestment_principal_kept_separate_and_compound_whole_periods():
    v = invoice()
    low = reinvest_to_maturity(v, nominal_annual_percent=F(0))
    high = reinvest_to_maturity(v, nominal_annual_percent=F(6))
    assert low["terminal_per100"] == 115
    assert high["principal_per100"] == 100
    assert high["terminal_per100"] > low["terminal_per100"]
    assert high["terminal_over_dirty_invoice"] == high["terminal_per100"] / v["dirty_per100"]
    with pytest.raises(ValueError):
        reinvest_to_maturity(v, nominal_annual_percent=F(-1))
