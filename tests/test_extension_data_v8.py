from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.equity_basis_sensitivity import (
    basis_coverage,
    conflict_sensitivity,
    fixed_vendor_sample,
    matched_vendor_gap,
)


def _inputs():
    calendar = pd.bdate_range("2020-01-01", periods=8)
    membership = pd.DataFrame({"ticker": ["A", "A", "B"], "start": [calendar[0], calendar[5], calendar[0]],
                               "end": [calendar[3], calendar[-1], calendar[-1]]})
    lineage = pd.DataFrame({"date": calendar, "ticker": "A", "close": [1., 1., 2., 2., 3., 3., 4., 5.],
                            "source_close": [1., 2., 4., 5., 6., 7., 8., 10.],
                            "source_id": ["yahoo:A"] * 6 + ["yahoo:B"] * 2,
                            "identity_seam": [False] * 6 + [True, False],
                            "vendor_conflict_assumed": [False, True, False, False, False, True, False, False],
                            "price_basis": ["legacy_cache_basis_unverified"] * 6 + ["provider_adjusted_close"] * 2})
    return calendar, membership, lineage


def test_m281_strict_basis_does_not_treat_legacy_similarity_as_declaration():
    calendar, membership, lineage = _inputs()
    report = basis_coverage(lineage, membership, calendar)
    strict = report["policies"]["strict_provider_declared_adjusted"]
    broad = report["policies"]["all_declared_and_unverified"]
    assert strict["eligible_rows"] == 2
    assert broad["eligible_rows"] == 8
    assert strict["member_slots"] == broad["member_slots"] == 15
    assert strict["priced_member_slots"] == 2 and broad["priced_member_slots"] == 7
    assert not report["independent_adjustment_authenticity_verified"]
    lineage.loc[0, "price_basis"] = "correlation_verified_adjustment"
    with pytest.raises(ValueError, match="unknown price-basis"):
        basis_coverage(lineage, membership, calendar)


def test_m282_strict_empty_basis_explicit_zero_support():
    calendar, membership, lineage = _inputs()
    lineage["price_basis"] = "legacy_cache_basis_unverified"
    result = basis_coverage(lineage, membership, calendar)["policies"]["strict_provider_declared_adjusted"]
    assert result["eligible_rows"] == result["priced_assets"] == result["sessions_with_any_eligible_bar"] == 0
    assert result["member_coverage"] == 0.0
    assert result["coverage_by_year"][0]["missing_member_slots"] == 15


def test_m283_conflict_sensitivity_same_spell_precise_and_never_seam():
    calendar, membership, lineage = _inputs()
    result = conflict_sensitivity(lineage, membership, calendar)
    assert result["eligible_flagged_conflicts"] == 1  # second flag at first day of new spell
    assert result["excluded_flagged_conflicts"] == 1
    assert result["identity_seams_never_bridged"] == 1
    assert result["fixed_calendar_same_spell_source_intervals"] == 4
    assert result["policies"]["neutralize"]["affected_return_mean"] == 0
    assert result["policies"]["retain_source"]["affected_return_mean"] == pytest.approx(1.)
    assert result["policies"]["omit_interval"]["omitted_intervals"] == 1


def test_m284_no_return_across_missing_session_even_if_both_vendors_skip():
    calendar = pd.bdate_range("2020-01-01", periods=5)
    series = pd.Series([1., 2., 3., 4.], index=calendar.delete(2))
    result = matched_vendor_gap(series, series, calendar, [(calendar[0], calendar[-1])])
    assert result["eligible_intervals"] == 4
    assert result["matched_intervals"] == 2
    assert result["neither"] == 2
    assert np.all(result["absolute_gaps"] == 0)


def test_m285_fixed_vendor_sample_counts_missing_and_identity_transitions(tmp_path):
    calendar = pd.bdate_range("2020-01-01", periods=4)
    membership = pd.DataFrame({"ticker": ["A", "B"], "start": [calendar[0]] * 2, "end": [calendar[-1]] * 2})
    result = fixed_vendor_sample(membership, calendar, tmp_path, {}, size=2)
    assert result["eligible_intervals"] == result["neither"] == 6
    assert result["matched_intervals"] == 0
    assert result["absolute_return_disagreement_quantiles"]["0.5"] is None
    source = pd.Series(["A", "A", "B", "B"], index=calendar)
    price = pd.Series([1., 2., 3., 4.], index=calendar)
    gap = matched_vendor_gap(price, price, calendar, [(calendar[0], calendar[-1])], source_identity=source)
    assert gap["membership_intervals"] == 3
    assert gap["eligible_intervals"] == gap["matched_intervals"] == 2
    assert gap["excluded_source_identity_intervals"] == 1


def test_m286_bundle_audit_refuses_missing_manifest(tmp_path):
    from quantai.data.equity_basis_sensitivity import audit_basis_sensitivity

    with pytest.raises(ValueError, match="manifest gate"):
        audit_basis_sensitivity(tmp_path, tmp_path)
