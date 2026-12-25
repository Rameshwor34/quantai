from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.equity_missingness_bounds import audit_missingness, cohort_transition_audit, return_bounds


def _fixture():
    dates = pd.bdate_range("2020-01-01", periods=5)
    membership = pd.DataFrame({"ticker": ["A", "B", "C", "D"], "start": [dates[0]] * 4,
                               "end": [dates[-1], dates[1], dates[-1], dates[-1]]})
    rows = []
    for ticker in ("A", "B", "D"):
        for i, date in enumerate(dates):
            if ticker == "A" and i == 2:
                continue
            rows.append({"date": date, "ticker": ticker, "close": float(10 + i), "volume": 0. if ticker == "A" and i == 1 else 1.,
                         "source_id": ticker if ticker != "D" or i < 2 else "D_NEW",
                         "identity_seam": ticker == "D" and i == 2,
                         "vendor_conflict_assumed": ticker == "D" and i == 3,
                         "price_basis": "provider_adjusted_close" if ticker == "A" else "legacy_cache_basis_unverified"})
    return pd.DataFrame(rows), membership, dates


def test_m561_start_cohort_denominator_and_endpoint_reason_counts():
    p, membership, calendar = _fixture()
    report = cohort_transition_audit(p, membership, calendar, year=2020, basis_policy="all_declared_and_unverified")
    counts = report["endpoint_availability_counts"]
    assert sum(counts.values()) == 14  # A, C, D: four transitions; B: two
    assert counts == {"both_missing": 4, "start_missing": 1, "end_missing": 1, "both_present": 8}
    reasons = report["return_admission_reason_counts"]
    assert reasons["membership_boundary"] == 1
    assert reasons["source_identity_boundary"] == 1
    assert reasons["unresolved_vendor_conflict"] == 2
    assert sum(reasons.values()) == 14


def test_m562_conditional_partial_mean_bounds_no_missing_imputation():
    report = return_bounds([.2, -.1], 4)
    assert report["observed_only_mean"] == pytest.approx(.05)
    assert report["known_contribution_full_denominator"] == pytest.approx(.025)
    assert report["conditional_lower"] == pytest.approx(-.475)
    assert report["conditional_upper"] is None and report["upper_unbounded"]
    assert report["missing_cap_upper_sensitivity"]["0.2"] == pytest.approx(.125)
    # Positive known extreme remains unmodified by a missing-only cap.
    assert return_bounds([3.], 2, missing_caps=(.2,))["missing_cap_upper_sensitivity"]["0.2"] == pytest.approx(1.6)


def test_m563_threshold_partial_bounds_all_and_no_unknowns():
    full = return_bounds([-.15, .05], 2)
    assert full["conditional_lower"] == pytest.approx(-.05)
    assert full["conditional_upper"] == pytest.approx(-.05)
    assert full["negative_rate_bounds"] == [.5, .5]
    unknown = return_bounds([], 3)
    assert unknown["conditional_lower"] == -1
    assert unknown["conditional_upper"] is None
    assert unknown["negative_rate_bounds"] == [0., 1.]
    assert return_bounds([], 0)["loss_ge_10pct_rate_bounds"] is None
    with pytest.raises(ValueError):
        return_bounds([-1.1], 1)


def test_m564_strict_basis_and_liquidity_are_not_price_presence():
    p, membership, calendar = _fixture()
    broad = cohort_transition_audit(p, membership, calendar, year=2020, basis_policy="all_declared_and_unverified")
    strict = cohort_transition_audit(p, membership, calendar, year=2020, basis_policy="strict_provider_declared_adjusted")
    assert strict["pooled_member_interval_bounds"]["expected"] == broad["pooled_member_interval_bounds"]["expected"]
    assert strict["pooled_member_interval_bounds"]["known"] < broad["pooled_member_interval_bounds"]["known"]
    assert broad["positive_volume_both_endpoints"] < broad["endpoint_availability_counts"]["both_present"]
    assert broad["asset_cohorts_with_unknown_intervals"] == 4
    assert broad["longest_consecutive_unknown_intervals"] == 4
    p["price_basis"] = "legacy_cache_basis_unverified"
    none = cohort_transition_audit(p, membership, calendar, year=2020, basis_policy="strict_provider_declared_adjusted")
    assert none["pooled_member_interval_bounds"]["known"] == 0
    assert none["pooled_member_interval_bounds"]["conditional_lower"] == -1


def test_m565_exact_equal_session_bounds_separate_from_pooled_bounds():
    p, membership, calendar = _fixture()
    report = cohort_transition_audit(p, membership, calendar, year=2020, basis_policy="all_declared_and_unverified")
    assert report["nonempty_cohort_intervals"] == 4
    assert report["equal_session_mean_bounds"]["upper_unbounded"]
    assert report["equal_session_mean_bounds"]["conditional_lower"] != report["pooled_member_interval_bounds"]["conditional_lower"]


def test_m566_unverified_reconstruction_manifest_refused(tmp_path):
    with pytest.raises(ValueError, match="manifest gate"):
        audit_missingness(tmp_path, tmp_path)
