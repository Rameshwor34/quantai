from datetime import date
from decimal import Decimal

import pytest

from quantai.research.sovereign_cross_market import (
    WINDOWS,
    as_bp_ticks,
    clock,
    failed_attempts,
    panel,
    summary,
)


def q(v2="2", v10="3"):
    return {"2 Yr": Decimal(v2) if v2 is not None else None,
            "10 Yr": Decimal(v10) if v10 is not None else None}


D1, D2, D3, D4 = (date(2025, 1, d) for d in (1, 2, 3, 4))


@pytest.mark.parametrize("value,expected", [("1", 10000), ("-0.005", -50), ("0", 0), ("2.1234", 21234)])
def test_units(value, expected):
    assert as_bp_ticks(Decimal(value)) == expected


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"), Decimal("0.00001"), 1])
def test_invalid_quote(value):
    with pytest.raises(ValueError):
        as_bp_ticks(value)


def test_no_fill_and_no_imputation():
    p = panel({D1: 10000, D2: 10000, D4: 10000}, {D1: 5000, D3: 5000},
              {D1: q(), D2: q(), D3: q(), D4: q(None)}, D1, D4)
    assert p["native_exact_common_complete_labels"] == 1
    assert p["US_Treasury_selected_tenors_complete"] == 3
    assert p["Treasury_without_both_policy_labels"] == 3
    assert p["policy_label_states_on_Treasury_dates"] == {
        "US_policy_JP_policy": 1, "US_policy_no_JP_policy": 2, "no_US_policy_JP_policy": 1}
    assert p["actual_historical_as_issued_support"] == 0


def test_exact_same_common_support_for_metrics():
    p = panel({D1: 20000, D2: 30000}, {D1: 10000, D2: 40000},
              {D1: q("2.00", "3.00"), D2: q("4.00", "3.00"), D3: q("6", "7")}, D1, D3)
    assert p["US_minus_JP_policy_gap"] == {"count": 2, "median_basis_points": 0, "negative": 1, "zero": 0, "positive": 1}
    assert p["US_10y_minus_2y_par_slope"]["median_basis_points"] == 0
    assert p["US_2y_par_minus_US_policy"]["median_basis_points"] == 50
    assert p["joint_sign_counts"] == {"positive_gap_positive_slope": 1, "negative_gap_negative_slope": 1}


def test_zero_versus_absence():
    p = panel({D1: 0, D2: 0}, {D1: 0}, {D1: q("0", "0"), D2: q()}, D1, D2)
    assert p["US_minus_JP_policy_gap"]["zero"] == 1
    assert p["native_exact_common_complete_labels"] == 1
    assert p["US_10y_minus_2y_par_slope"]["zero"] == 1


def test_empty_has_no_fake_median():
    p = panel({D1: 0}, {D2: 0}, {D1: q()}, D1, D2)
    assert p["US_minus_JP_policy_gap"]["median_basis_points"] is None
    assert p["common_complete_last_label"] is None


def test_bounds_and_reverse_window():
    p = panel({D1: 10000, D2: 20000}, {D1: 0, D2: 0}, {D1: q(), D2: q()}, D2, D2)
    assert p["native_exact_common_complete_labels"] == 1
    assert p["US_minus_JP_policy_gap"]["median_basis_points"] == 200
    with pytest.raises(ValueError):
        panel({}, {}, {}, D2, D1)


def test_window_boundaries_are_disjoint():
    assert all(a <= b for a, b in WINDOWS)
    assert all(WINDOWS[i][1] < WINDOWS[i+1][0] for i in range(len(WINDOWS)-1))
    assert WINDOWS[2][0] == date(2024, 3, 21)
    assert WINDOWS[3][0] == date(2024, 8, 1)


@pytest.mark.parametrize("v,want", [([], None), ([-1, 0], -0.005), ([0, 0], 0.0), ([100, 200, 300], 2.0)])
def test_median(v, want):
    assert summary(v)["median_basis_points"] == want


@pytest.mark.parametrize("v", ["2026-12-26T01:00:00", "2026-12-26T01:00:00+09:00"])
def test_non_utc_rejected(v):
    with pytest.raises(ValueError):
        clock(v)


def test_fake_success_or_wrong_failed_receipt_blocked():
    with pytest.raises(ValueError):
        failed_attempts(b'{"status":200}')
    with pytest.raises(ValueError):
        failed_attempts(b" " * 568)
