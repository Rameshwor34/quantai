from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction as F

import pytest

from quantai.data.treasury_macro import Archive
from quantai.research.historical_joint_factor_review import (
    FACTOR_NAMES,
    MAX_ABS_DOLLAR_BP,
    SCALE,
    _integer_point_change,
    _map,
    _moment,
    audit,
    prior_covariances,
    stress_windows,
)

D = date.fromisoformat
W = (("fictional", D("2024-01-02"), D("2024-01-05")),)


def archive(rows):
    return Archive(
        "nominal",
        ("2 Yr", "10 Yr"),
        {
            D(k): {"2 Yr": None if a is None else Decimal(a), "10 Yr": None if b is None else Decimal(b)}
            for k, a, b in rows
        },
        datetime(2026, 12, 26, tzinfo=UTC),
    )


def f(v):
    return None if v is None else F(**v)


def test_exact_joint_reference_path_and_attribution():
    a = archive(
        [
            ("2024-01-02", "4", "5"),
            ("2024-01-03", "5", "4"),
            ("2024-01-04", "3", "6"),
            ("2024-01-05", "4.3", "5.2"),
        ]
    )
    h = {
        D("2024-01-02"): 1000000,
        D("2024-01-03"): 1010000,
        D("2024-01-04"): 990000,
        D("2024-01-05"): 1020000,
    }
    row = stress_windows(a, h, W)[0]
    assert row["complete_joint_observed_path"]
    assert [f(row["endpoint_shock_bp"][k]) for k in FACTOR_NAMES] == [30, 20, 200]
    p = row["profiles"]["long_end_concentrated"]
    assert f(p["endpoint"]["two_rate_factor_pnl_minor"]) == -11000
    assert f(p["endpoint"]["dollar_index_factor_pnl_minor"]) == 30000
    assert f(p["endpoint"]["conditional_pnl_minor"]) == 19000
    assert (
        f(p["endpoint"]["alternative_rate_level_pnl_minor"])
        + f(p["endpoint"]["alternative_rate_slope_pnl_minor"])
        + f(p["endpoint"]["dollar_index_factor_pnl_minor"])
        == 19000
    )
    # Jan 4 gives matched -100, +100, -100 bp; no independent max.
    assert p["maximum_observed_joint_path_loss"]["source_date"] == "2024-01-04"
    assert f(p["maximum_observed_joint_path_loss"]["conditional_pnl_minor"]) == -45000


@pytest.mark.parametrize("missing", ["h10_nd", "treasury_missing", "h10_label_missing"])
def test_one_sided_missing_withholds_path_retains_endpoint(missing):
    rows = [("2024-01-02", "4", "5"), ("2024-01-03", "5", "4"), ("2024-01-05", "4.3", "5.2")]
    h = {D("2024-01-02"): 1000000, D("2024-01-03"): 1010000, D("2024-01-05"): 1020000}
    if missing == "h10_nd":
        h[D("2024-01-03")] = None
    elif missing == "treasury_missing":
        rows.pop(1)
    else:
        h.pop(D("2024-01-03"))
    row = stress_windows(archive(rows), h, W)[0]
    assert row["exact_endpoint_support"]
    assert not row["complete_joint_observed_path"]
    assert row["incomplete_three_factor_labels"] == 1
    for p in row["profiles"].values():
        assert p["endpoint"] is not None
        assert p["maximum_observed_joint_path_loss"] is None


def test_both_sources_absent_h10_nd_label_count_not_fabricated():
    a = archive([("2024-01-02", "4", "5"), ("2024-01-05", "4.3", "5.2")])
    h = {D("2024-01-02"): 1000000, D("2024-01-03"): None, D("2024-01-05"): 1020000}
    row = stress_windows(a, h, W)[0]
    assert row["h10_nd_and_no_treasury_source_label"] == 1
    assert row["union_observed_or_treasury_source_labels"] == 2
    assert row["complete_joint_observed_path"]


def test_endpoints_and_linear_domain():
    a = archive([("2024-01-02", "4", "5"), ("2024-01-03", "4", "5"), ("2024-01-05", "4.3", "5.2")])
    h = {D("2024-01-02"): 1000000, D("2024-01-03"): 1200000, D("2024-01-05"): 1020000}
    row = stress_windows(a, h, W)[0]
    assert row["outside_domain_labels"] == 1
    assert not row["complete_joint_observed_path"]
    assert row["profiles"]["short_end_concentrated"]["endpoint"] is not None
    h[D("2024-01-02")] = None
    assert not stress_windows(a, h, W)[0]["exact_endpoint_support"]
    assert _map((F(0), F(0), F(MAX_ABS_DOLLAR_BP)), "long_end_concentrated") is not None
    assert _map((F(0), F(0), F(MAX_ABS_DOLLAR_BP) + F(1, 100)), "long_end_concentrated") is None


def test_exact_covariance_rank_one_and_constant():
    # Inputs are integer 1/10000bp ticks; sample covariance hand witnesses.
    rows = [(SCALE, 2 * SCALE, 0), (2 * SCALE, 4 * SCALE, 0), (3 * SCALE, 6 * SCALE, 0)]
    m = _moment(rows)
    assert m["n"] == 3 and m["exact_covariance_psd"]
    assert [[f(x) for x in row] for row in m["covariance_bp2_exact"]] == [[1, 2, 0], [2, 4, 0], [0, 0, 0]]
    assert m["correlation_12dp"][0][1] == "1.000000000000"
    assert m["correlation_12dp"][0][2] is None
    assert m["correlation_12dp"][2][2] is None
    assert _moment(rows[:1])["covariance_bp2_exact"] is None


def test_exact_negative_correlation_and_fraction_rounding():
    m = _moment([(0, 0, 0), (SCALE, -SCALE, 2 * SCALE), (2 * SCALE, -2 * SCALE, 4 * SCALE)])
    assert m["correlation_12dp"][0][1] == "-1.000000000000"
    assert m["correlation_12dp"][0][2] == "1.000000000000"
    assert _integer_point_change((F(1), F(2), 1000001), (F(2), F(4), 1000002)) == (
        SCALE,
        2 * SCALE,
        round(F(10000 * SCALE, 1000001)),
    )
    assert _integer_point_change(None, (F(1), F(2), 1000001)) is None


def test_covariance_candidate_axis_no_bridging_missing_weekdays():
    # Tue missing joint support; Fri→Mon is separate, no Tue bridge.
    a = archive(
        [
            ("2024-01-01", "4", "5"),
            ("2024-01-03", "4.1", "5.1"),
            ("2024-01-04", "4.2", "5.3"),
            ("2024-01-05", "4.4", "5.4"),
            ("2024-01-08", "4.5", "5.2"),
        ]
    )
    h = {
        D(k): v
        for k, v in [
            ("2024-01-01", 1000000),
            ("2024-01-02", None),
            ("2024-01-03", 1010000),
            ("2024-01-04", 1020000),
            ("2024-01-05", 1030000),
            ("2024-01-08", 1020000),
        ]
    }
    r = prior_covariances(a, h, (("test", D("2024-01-01"), D("2024-01-08")),))[0][
        "calendar_day_interval_strata"
    ]
    assert r["1"]["candidate_adjacent_weekday_pairs"] == 4
    assert r["1"]["n"] == 2
    assert r["1"]["withheld_incomplete_endpoints"] == 2
    assert r["1"]["missing_endpoint_partition"] == {"start_only": 1, "end_only": 1, "both": 0}
    assert r["3"]["candidate_adjacent_weekday_pairs"] == 1 and r["3"]["n"] == 1
    assert r["3"]["covariance_bp2_exact"] is None


@pytest.mark.parametrize("bad", [{D("2024-01-02"): 0}, {D("2024-01-02"): 1.0}, {D("2024-01-06"): 1}])
def test_invalid_index_tick_contract(bad):
    a = archive([("2024-01-02", "4", "5"), ("2024-01-05", "4.3", "5.2")])
    with pytest.raises(ValueError):
        stress_windows(a, bad, W)


def test_source_pin_gate(tmp_path):
    (tmp_path / "source_receipt.json").write_text("[]")
    with pytest.raises(ValueError):
        audit(tmp_path)
