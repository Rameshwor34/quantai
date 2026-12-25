from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.equity_restatement_footprint import footprint, mechanical_cutoff_levels, validated_rows


def witness():
    return pd.DataFrame({"date": pd.date_range("2020-01-01", periods=5), "ticker": "A",
                         "source_close": [4., 8., 16., 32., 40.], "close": [16., 32., 32., 32., 40.],
                         "volume": [1e5, 0., 1e5, 1e5, 1e5], "source_id": ["X", "X", "X", "Y", "Y"],
                         "identity_seam": [False, False, False, True, False],
                         "vendor_conflict_assumed": [False, False, True, False, False],
                         "member_on_date": [True, False, True, True, True]})


@pytest.mark.parametrize("key,value", [("close", 0.), ("volume", -1.), ("source_close", np.inf), ("ticker", ""),
                                       ("source_id", None), ("identity_seam", "false")])
def test_m641_malformed_lineage(key, value):
    f = witness()
    f[key] = f[key].astype(object)
    f.loc[0, key] = value
    with pytest.raises(ValueError):
        validated_rows(f)


def test_m641_duplicate():
    f = witness()
    with pytest.raises(ValueError, match="duplicate"):
        validated_rows(pd.concat([f, f.iloc[:1]]))


def test_m642_exact_reverse_event_reconstruction():
    r = footprint(witness(), expected_member_slots=6)
    assert r["factor_min"] == pytest.approx(1)
    assert r["factor_max"] == pytest.approx(4)
    assert r["max_log_reconstruction_residual"] < 1e-12
    assert [e["event_factor"] for e in r["events"]] == pytest.approx([2., 2.])
    f = witness()
    f.loc[0, "close"] += 1
    with pytest.raises(ValueError, match="undocumented level"):
        footprint(f, expected_member_slots=6)


def test_m642_undocumented_identity_transition():
    f = witness()
    f.loc[3, "identity_seam"] = False
    with pytest.raises(ValueError, match="source transition"):
        footprint(f, expected_member_slots=6)


def test_m643_prior_distinct_and_member_footprint():
    r = footprint(witness(), expected_member_slots=6)
    assert r["overall"] == {"priced_rows": 5, "changed_rows": 3, "changed_member_rows": 2,
                            "changed_nonmember_rows": 1, "zero_volume_rows": 1, "changed_zero_volume_rows": 1}
    assert r["events"][0]["prior_rows_exposed"] == 2
    assert r["events"][0]["boundary_row_changed_by_later_events"]
    assert r["events"][1]["prior_member_rows_exposed"] == 2
    assert r["affected_source_spells"][0]["changed_rows"] == 3
    assert r["yearly"]["2020"] == r["overall"]
    assert r["missing_member_slots"] == 2


def test_m644_crossings_and_zero_volume():
    r = footprint(witness(), expected_member_slots=6)
    assert r["absolute_price_threshold_crossings"]["5.0"]["up"] == 1
    assert r["absolute_price_threshold_crossings"]["20.0"]["up"] == 2
    assert r["close_times_reported_volume_threshold_crossings"]["1000000.0"]["up"] == 1
    assert r["close_times_reported_volume_threshold_crossings"]["1000000.0"]["member_up"] == 1


def test_m645_future_event_changes_retrospective_levels_not_cutoff_or_native():
    f = witness()
    original = mechanical_cutoff_levels(f, "2020-01-02")
    changed = f.copy()
    changed.loc[3:, "source_close"] *= 2
    changed.loc[:, "close"] *= 2
    assert footprint(changed, expected_member_slots=6)["factor_max"] == pytest.approx(8.)
    revised = mechanical_cutoff_levels(changed, "2020-01-02")
    np.testing.assert_array_equal(original["cutoff_close"], revised["cutoff_close"])
    np.testing.assert_array_equal(original["source_close"], revised["source_close"])
    assert not original["close"].equals(revised["close"])


def test_m646_aggregate_gate(monkeypatch, tmp_path):
    import quantai.data.equity_restatement_footprint as module
    folder = tmp_path / "raw/real"
    folder.mkdir(parents=True)
    for name in ("equities_provenance.parquet", "equities_candidate_membership.parquet", "equities_provenance.json"):
        (folder / name).write_text("witness")
    monkeypatch.setattr(module, "audit_reconstruction", lambda *args: {"coverage": [{"member_slots": 6}], "window": {},
                        "verified_source_files": 1, "metadata_sha256": "a"})
    monkeypatch.setattr(module, "read_table", lambda *args: witness())
    a = module.audit_restatement_footprint(tmp_path, tmp_path)
    assert a == module.audit_restatement_footprint(tmp_path, tmp_path)
    (folder / "equities_provenance.json").write_text("changed")
    assert a["aggregate_sha256"] != module.audit_restatement_footprint(tmp_path, tmp_path)["aggregate_sha256"]
