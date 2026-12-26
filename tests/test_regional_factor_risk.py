from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data import regional_factor_risk as m
from quantai.data.ecb_reference_fx import ReferenceRow


def factor_rows(days):
    return {r: {d: {f: Decimal("1.00") for f in m.FACTOR_FIELDS} for d in days} for r in m.REGIONS}


def external(days):
    return ({d: ReferenceRow(d, {"EUR": Fraction(1), "JPY": Fraction(100), "USD": Fraction(1)}) for d in days},
            {d: {"10 Yr": Decimal("4.00"), "2 Yr": Decimal("3.00")} for d in days})


def test_market_exposure_exact_half_tick():
    days = [date(2020, 1, 1)]
    rows = factor_rows(days)
    rows["europe"][days[0]]["Mkt-RF"] = Decimal("0.01")
    rows["japan"][days[0]]["Mkt-RF"] = Decimal("0.02")
    assert m.region_values(rows, days[0])["eu_jp_equal_market_exposure"] == 3


@pytest.mark.parametrize("value", [None, Decimal("NaN"), Decimal("1.001"), Decimal("1.005")])
def test_invalid_factor(value):
    days = [date(2020, 1, 1)]
    rows = factor_rows(days)
    rows["europe"][days[0]]["SMB"] = value
    if value is None:
        assert m.region_values(rows, days[0]) is None
    else:
        with pytest.raises(ValueError):
            m.region_values(rows, days[0])


@pytest.mark.parametrize("curve,eur,jpy,expected", [
    (9, 0, 0, "neither"), (-10, 0, 0, "curve_only"), (0, -m.FX_SCALE, 0, "fx_only"),
    (10, 0, m.FX_SCALE, "both"), (0, m.FX_SCALE-1, 0, "neither")])
def test_stress_exact_threshold(curve, eur, jpy, expected):
    assert m.stress_flags(curve, eur, jpy) == expected


def test_external_units_and_quote_direction():
    d = date(2020, 1, 1)
    e = d + timedelta(days=1)
    fx, nominal = external([d, e])
    fx[e] = ReferenceRow(e, {"EUR": Fraction(1), "USD": Fraction(101, 100), "JPY": Fraction(100)})
    nominal[e]["10 Yr"] = Decimal("4.10")
    out = m.cross_market(d, e, fx, nominal)
    assert out == {"curve_bp": 10, "eur_ticks": m.FX_SCALE, "jpy_ticks": m.FX_SCALE, "state": "both"}


def test_gap_missing_and_inverted():
    d = date(2020, 1, 1)
    e = d + timedelta(days=5)
    fx, nominal = external([d, e])
    assert m.cross_market(d, e, fx, nominal) is None
    assert m.cross_market(e, d, fx, nominal) is None
    assert m.cross_market(d, d, fx, nominal) is None
    e = d + timedelta(days=1)
    fx, nominal = external([d, e])
    nominal[e]["10 Yr"] = None
    assert m.cross_market(d, e, fx, nominal) is None


def test_covariance_identity_negative_covariance():
    dates = [date(2020, 1, 1) + timedelta(days=i) for i in range(40)]
    rows = factor_rows(dates)
    for i, d in enumerate(dates):
        rows["europe"][d]["Mkt-RF"] = Decimal(i % 2 * 2 - 1)
        rows["japan"][d]["Mkt-RF"] = -rows["europe"][d]["Mkt-RF"]
    out = m.summarize([(d, m.region_values(rows, d)) for d in dates])
    assert out["equal_exposure_exact_variance_identity"]
    assert out["eu_jp_rounded_population_covariance_tick_squared"] == -(m.FACTOR_SCALE**2)
    assert out["factor_moments"]["eu_jp_equal_market_exposure"]["population_variance_factor_tick_squared"] == 0
    assert out["equal_exposure_loo_year_mean_absolute_ticks_range"] is None


def test_suppressed_summary_and_loo():
    days = [date(y, 1, 1) + timedelta(days=i) for y in (2020, 2021) for i in range(30)]
    r = factor_rows(days)
    data = [(d, m.region_values(r, d)) for d in days]
    assert m.summarize(data[:29])["suppressed"]
    assert m.summarize(data)["equal_exposure_loo_year_mean_absolute_ticks_range"] == [m.FACTOR_SCALE]*2


def test_predecessor_disagreement_and_missing_label_no_bridge():
    days = [date(2020, 1, 1) + timedelta(days=i) for i in range(40)]
    rows = factor_rows(days)
    fx, nominal = external(days)
    del fx[days[7]]
    result = m.study(rows, fx, nominal, {})["2016-2024"]
    assert result["exclusive_missing_counts"] == {
        "factor_fields_missing": 0, "external_label_missing": 1,
        "predecessor_disagreement": 2, "external_endpoint_or_gap_failure": 0}
    assert result["all_regional_factor_complete"]["labels"] == 40
    assert result["external_joint_common"]["labels"] == 37
    assert sum(x["labels"] for x in result["contemporaneous_stress_cells"].values()) == 37


def test_monthly_emerging_separate():
    d = date(2020, 1, 1)
    rows = factor_rows([d])
    fx, nominal = external([d])
    out = m.study(rows, fx, nominal, {d: dict.fromkeys(m.FACTOR_FIELDS, Decimal("1.00"))})["2016-2024"]
    assert out["emerging_monthly_observed_labels"] == 1
    assert out["emerging_monthly_complete_selected_fields"] == 1
    assert out["emerging_monthly_expected_labels"] == 108
    with pytest.raises(ValueError):
        m.study(rows, fx, nominal, {d+timedelta(days=1): {}})


def test_bad_source_directory(tmp_path):
    with pytest.raises((ValueError, OSError)):
        m.receipt_bytes(tmp_path)


def test_unknown_region_or_stress_type():
    with pytest.raises(ValueError):
        m.study({}, {}, {}, {})
    with pytest.raises(ValueError):
        m.stress_flags(True, 0, 0)
