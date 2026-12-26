from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.data import global_macro_risk as m
from quantai.data.ecb_reference_fx import ReferenceRow


def fx_rows(month: date):
    return tuple(ReferenceRow(month + timedelta(days=i), {
        "EUR": Fraction(1), "USD": Fraction(2), "JPY": Fraction(200), "GBP": Fraction(1),
    }) for i in range((m.shift(month, 1) - month).days)
        if (month + timedelta(days=i)).weekday() < 5)


def test_cross_rate_directions():
    rows = fx_rows(date(2020, 1, 1))
    assert m.fx_means(rows)[date(2020, 1, 1)] == {
        "EUR": Fraction(2), "JPY": Fraction(1, 100), "GBP": Fraction(2)}


def test_missing_fx_rejects_complete_month():
    rows = fx_rows(date(2020, 1, 1))
    modified = ReferenceRow(rows[10].day, {**rows[10].rates, "JPY": None})
    assert not m.fx_means(rows[:10] + (modified,) + rows[11:])


@pytest.mark.parametrize("bad", ["missing_boundary", "few_days", "duplicate", "descending"])
def test_bad_calendar(bad):
    rows = fx_rows(date(2020, 1, 1))
    if bad == "missing_boundary":
        assert not m.fx_means(rows[5:])
    elif bad == "few_days":
        assert not m.fx_means(rows[:14])
    else:
        with pytest.raises(ValueError):
            m.fx_means(rows + (rows[-1 if bad == "duplicate" else 0],))


def rates():
    return {k: {date(2019, 12, 1): 200, date(2020, 1, 1): 300,
                date(2020, 2, 1): 400, date(2020, 3, 1): 500,
                date(2020, 4, 1): -100} for k in m.AREAS}


def test_lag_regime_no_target_or_recent_value():
    data = rates()
    target = date(2020, 4, 1)
    assert m.regime(data, target, 2) == m.REGIMES[0]
    data["US"][date(2020, 3, 1)] = -3
    assert m.regime(data, target, 2) == m.REGIMES[0]
    data["US"][date(2020, 2, 1)] = 0
    assert m.regime(data, target, 2) == m.REGIMES[2]
    del data["JP"][date(2020, 2, 1)]
    assert m.regime(data, target, 2) is None


@pytest.mark.parametrize("delta,expected", [(0, 3), (-1, 1), (1, 0)])
def test_consensus(delta, expected):
    data = {k: {date(2020, 1, 1): 0, date(2020, 2, 1): delta} for k in m.AREAS}
    assert m.regime(data, date(2020, 4, 1), 2) == m.REGIMES[expected]


def test_change_ticks_exact_and_threshold():
    assert m.change_ticks(Fraction(20), Fraction(19)) == m.TAIL
    assert m.change_ticks(Fraction(2), Fraction(3)) == 50 * m.SCALE
    with pytest.raises(ValueError):
        m.change_ticks(Fraction(0), Fraction(3))


def test_fixed_windows_same_joint_support_and_suppression():
    dates = [date(y, mo, 1) for y in range(1999, 2025) for mo in range(1, 13)]
    fx = {d: {k: Fraction(i+1) for k in m.FX} for i, d in enumerate(dates)}
    commodities = {d: {k: Fraction(i+1) for k in m.COMMODITIES} for i, d in enumerate(dates)}
    policy = {k: dict.fromkeys(dates, 20) for k in m.AREAS}
    missing = date(2000, 5, 1)
    del fx[missing]  # excludes May and June target months only
    del policy["US"][date(2001, 1, 1)]  # unions affected lag months
    r = m.study(fx, commodities, policy)["2000-2007"]
    assert r["coverage"]["missing_fx_endpoint"] == 2
    assert r["coverage"]["missing_any_lag_regime"] == 4
    assert r["coverage"]["joint_supported"] == 90
    assert r["outcomes_only_before_policy_coverage_filter"]["months"] == 94
    assert r["policy_area_missing_any_lag_month_counts"] == {"US": 4, "XM": 0, "JP": 0, "GB": 0}
    for lag in m.LAGS:
        groups = r["lagged_regimes"][str(lag)]
        assert sum(x["months"] for x in groups.values()) == 90
        assert groups[m.REGIMES[3]]["months"] == 90
        assert groups[m.REGIMES[0]]["suppressed"]
    assert r["regime_agreement_counts"] == {"2|3": 90, "2|4": 90, "3|4": 90}


def test_suppressed_leave_year_out_and_pairs():
    rows = [(d, dict.fromkeys(m.ASSETS, m.TAIL)) for d in m.months(2000, 2001)]
    assert m._metrics(rows[:11]) == {"months": 11, "calendar_years": 1, "suppressed": True}
    result = m._metrics(rows)
    assert result["pairs"]["EUR|gold"]["both_negative"] == 24
    assert result["assets"]["EUR"]["leave_one_calendar_year_out_mean_absolute_change_ticks_range"] == [abs(m.TAIL)] * 2
    assert m._metrics(rows[:23])["assets"]["gold"]["leave_one_calendar_year_out_mean_absolute_change_ticks_range"] is None


def test_invalid_source_files_rejected_before_parsing(tmp_path):
    with pytest.raises((ValueError, OSError)):
        m.receipt_bytes(tmp_path)


def test_unregistered_lag_and_bad_label():
    with pytest.raises(ValueError):
        m.regime(rates(), date(2020, 4, 1), 0)
    with pytest.raises(ValueError):
        m.shift(date(2020, 4, 2), -1)
