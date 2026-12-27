from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction as F

import pytest

from quantai.data.treasury_macro import Archive
from quantai.research.historical_curve_scenario_review import (
    MAX_ABS_SHOCK_BP,
    PROFILES,
    WINDOWS,
    _mapping,
    audit,
    review_windows,
)


def archive(rows):
    return Archive(
        "nominal",
        ("2 Yr", "10 Yr"),
        {
            date.fromisoformat(k): {
                "2 Yr": None if a is None else Decimal(a),
                "10 Yr": None if b is None else Decimal(b),
            }
            for k, a, b in rows
        },
        datetime(2026, 12, 26, tzinfo=UTC),
    )


def f(v):
    return None if v is None else F(**v)


W = (("fictional-window", date(2024, 1, 2), date(2024, 1, 5)),)


def test_exact_two_factor_and_coherent_path_not_independent_extrema():
    a = archive(
        [
            ("2024-01-02", "4", "5"),
            ("2024-01-03", "5", "4"),
            ("2024-01-04", "3", "6"),
            ("2024-01-05", "4.3", "5.2"),
        ]
    )
    row = review_windows(a, W)[0]
    assert row["complete_observed_path_support"]
    assert f(row["endpoint_shock_bp"]["2Y"]) == 30
    assert f(row["endpoint_shock_bp"]["10Y"]) == 20
    assert f(row["endpoint_shock_bp"]["10Y_minus_2Y_change"]) == -10
    p = row["profiles"]["long_end_concentrated"]
    assert f(p["endpoint_mapping"]["short_end_pnl_minor"]) == -3000
    assert f(p["endpoint_mapping"]["long_end_pnl_minor"]) == -8000
    assert f(p["endpoint_mapping"]["total_conditional_minor"]) == -11000
    assert f(p["endpoint_mapping"]["level_pnl_minor"]) + f(p["endpoint_mapping"]["slope_pnl_minor"]) == -11000
    # Worst joint same-date shock is 2Y down 100,10Y up100: -30000,
    # never impossible independent maxima 2Y up100 and 10Y up100.
    assert p["maximum_observed_path_loss_mapping"]["source_date"] == "2024-01-04"
    assert f(p["maximum_observed_path_loss_mapping"]["total_conditional_minor"]) == -30000


def test_unknown_interior_does_not_erase_supported_endpoint():
    a = archive([("2024-01-02", "4", "5"), ("2024-01-03", None, "4"), ("2024-01-05", "4.3", "5.2")])
    row = review_windows(a, W)[0]
    assert row["exact_endpoints_supported"]
    assert not row["complete_observed_path_support"]
    assert row["date_labels_incomplete_two_factor"] == 1
    for p in row["profiles"].values():
        assert p["endpoint_mapping"] is not None
        assert p["maximum_observed_path_loss_mapping"] is None


@pytest.mark.parametrize(
    "rows",
    [
        [("2024-01-03", "4", "5"), ("2024-01-05", "4.3", "5.2")],
        [("2024-01-02", "4", "5"), ("2024-01-04", "4.3", "5.2")],
        [("2024-01-02", "4", None), ("2024-01-05", "4.3", "5.2")],
    ],
)
def test_no_nearest_or_forwardfill_endpoint(rows):
    row = review_windows(archive(rows), W)[0]
    assert not row["exact_endpoints_supported"]
    assert not row["complete_observed_path_support"]
    assert row["endpoint_shock_bp"] is None
    assert all(p["endpoint_mapping"] is None for p in row["profiles"].values())


def test_linear_domain_and_exact_boundary():
    a = archive([("2024-01-02", "4", "5"), ("2024-01-03", "7.01", "5"), ("2024-01-05", "4.3", "5.2")])
    row = review_windows(a, W)[0]
    assert row["date_labels_outside_stipulated_linear_domain"] == 1
    assert not row["complete_observed_path_support"]
    assert row["profiles"]["stipulated_twist"]["endpoint_mapping"] is not None
    assert _mapping((F(MAX_ABS_SHOCK_BP), F(0)), PROFILES["stipulated_twist"]) is not None
    assert _mapping((F(MAX_ABS_SHOCK_BP) + F(1, 100), F(0)), PROFILES["stipulated_twist"]) is None


def test_no_duplicate_or_reverse_windows():
    a = archive([("2024-01-02", "4", "5"), ("2024-01-05", "4.3", "5.2")])
    with pytest.raises(ValueError):
        review_windows(a, W + W)
    with pytest.raises(ValueError):
        review_windows(a, (("bad", W[0][2], W[0][1]),))
    assert len(WINDOWS) == 4


def test_source_pin_gate_refuses_unverified_directory(tmp_path):
    (tmp_path / "source_receipt.json").write_text("[]")
    with pytest.raises(ValueError):
        audit(tmp_path)
