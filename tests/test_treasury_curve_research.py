from datetime import date, timedelta
from decimal import Decimal

import pytest

from quantai.data import treasury_curve_research as m


def fixture(days):
    n = {d: {f"{y} Yr": Decimal(y)/10 for y in m.FULL} | {
        "3 Mo": Decimal("1.00"), "6 Mo": Decimal("1.10")} for d in days}
    r = {d: {f"{y} YR": Decimal(y)/20 for y in m.FULL} for d in days}
    b = {d: {"13 WEEKS BANK DISCOUNT": Decimal("0.97"), "13 WEEKS COUPON EQUIVALENT": Decimal("1.01"),
             "26 WEEKS BANK DISCOUNT": Decimal("1.05"), "26 WEEKS COUPON EQUIVALENT": Decimal("1.11")}
         for d in days}
    return n, r, b


@pytest.mark.parametrize("value,expected", [(Decimal("1.23"), 123), (Decimal("-0.05"), -5), (None, None)])
def test_quote_units(value, expected):
    assert m.quote_bp(value) == expected


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("1.001"), 2])
def test_bad_quote_units(value):
    with pytest.raises(ValueError):
        m.quote_bp(value)


def test_exact_grid_and_decomposition():
    d = date(2020, 1, 1)
    n, r, _ = fixture([d])
    out = m.curve_at(n, r, d, m.CORE)
    assert out["spread_10y"] == 50
    assert out["nominal_20y_minus_10y"] == 100
    assert out["real_20y_minus_10y"] == 50
    assert out["spread_20y_minus_10y"] == 50
    assert out["nominal_endpoint"] - out["real_endpoint"] == out["spread_endpoint"]
    with pytest.raises(ValueError):
        m.curve_at(n, r, d, (3, 5))


def test_no_interpolation_or_cross_date():
    d = date(2020, 1, 1)
    e = d+timedelta(days=1)
    n, r, _ = fixture([d, e])
    del n[d]["7 Yr"]
    assert m.curve_at(n, r, d, m.CORE) is None
    assert m.curve_at(n, r, d, (5,)) is not None
    del r[e]
    assert m.curve_at(n, r, e, m.CORE) is None


def test_bill_convention_and_approximate_proxy():
    d = date(2020, 1, 1)
    n, _, b = fixture([d])
    out = m.bill_at(n, b, d)
    assert out["13w_coupon_minus_discount"] == 4
    assert out["13w_coupon_minus_nominal_month_proxy"] == 1
    assert out["10y_minus_13w_coupon"] == -1
    assert out["10y_minus_13w_discount"] == 3
    assert out["10y_minus_13w_nominal_month_proxy"] == 0
    del b[d]["26 WEEKS COUPON EQUIVALENT"]
    assert m.bill_at(n, b, d) is None


@pytest.mark.parametrize("p,expected", [(5, 1), (50, 10), (95, 19)])
def test_nearest_rank(p, expected):
    assert m.nearest_rank(list(range(1, 21)), p) == expected


def test_suppression_and_mean_ties_even():
    assert m.summary([1]*29)["suppressed"]
    assert m.summary([0, 1]*15)["mean_bp_rounded"] == 0
    assert m.summary([1, 2]*15)["mean_bp_rounded"] == 2


def test_missing_maturity_nested_cohorts_and_proxy():
    days = [date(2020, 1, 1)+timedelta(days=i) for i in range(60)]
    n, r, b = fixture(days)
    for day in days[:20]:
        r[day]["30 YR"] = None
    del n[days[30]]["20 Yr"]
    del b[days[40]]["13 WEEKS BANK DISCOUNT"]
    x = m.study(n, r, b)["2008-12-2021-12-05"]
    assert x["maturity_specific"]["5"]["same_maturity_complete"]["labels"] == 60
    assert x["maturity_specific"]["30"]["same_maturity_complete"]["labels"] == 40
    assert x["core_5_7_10_20y"]["labels"] == 59
    assert x["full_5_7_10_20_30y"]["labels"] == 39
    assert x["core_metrics_restricted_to_full_support"]["labels"] == 39
    assert x["bill_convention_common"]["labels"] == 59
    assert x["bill_convention_common"]["inversion_sign_disagreement"]["13w"]["coupon_vs_discount"] == 59
    assert x["core_curve_spread_10y_adjacent_change"]["gap_or_predecessor_rejections"] == 1


def test_gap_or_source_predecessor_no_bridge():
    d = date(2020, 1, 1)
    e = d+timedelta(days=2)
    f = e+timedelta(days=5)
    data = [(x, {"spread": 1}) for x in (d, e, f)]
    out = m.changes(data, ({d, d+timedelta(days=1), e, f}, {d, e, f}), "spread")
    assert out["candidate_pairs"] == 2
    assert out["gap_or_predecessor_rejections"] == 2


def test_exact_method_boundary_no_cross_change():
    days = [date(2021, 12, 5), date(2021, 12, 6)]
    n, r, b = fixture(days)
    result = m.study(n, r, b)
    for key in ("2008-12-2021-12-05", "2021-12-06-2024"):
        assert result[key]["core_5_7_10_20y"]["labels"] == 1
        assert result[key]["core_curve_spread_10y_adjacent_change"]["candidate_pairs"] == 0


def test_leave_year_out_requires_each_omission():
    days = [date(y, 1, 1)+timedelta(days=i) for y in (2020, 2021) for i in range(30)]
    data = [(d, {"spread": i//30}) for i, d in enumerate(days)]
    assert m.leave_year_out(data, "spread")["range_mean_bp"] == [0, 1]
    assert m.leave_year_out(data[:-1], "spread")["range_mean_bp"] is None


def test_missing_source(tmp_path):
    with pytest.raises((ValueError, OSError)):
        m.receipt_bytes(tmp_path)
