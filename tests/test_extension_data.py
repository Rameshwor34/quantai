"""QuantAI extension M01-M06 regression witnesses."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.audit import cross_source_audit, membership_check, schema_check
from quantai.data.coinmetrics import btc_monthly_from_daily, difficulty_from_hashrate
from quantai.data.loaders import load_membership, load_price_panel, wide_from_long
from quantai.data.manifest import admission_gate, register_dataset, verify_manifest
from quantai.data.pit import PointInTimeUniverse


def market_panel():
    return pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=6),
        "ticker": "AAA",
        "close": [100., 110., 90., 105., 115., 125.],
        "volume": 10.,
    })


def test_m01_manifest_fail_closed_on_metadata_and_unknown_name(tmp_path):
    (tmp_path / "data").write_bytes(b"abc")
    m = {"datasets": {}}
    entry = register_dataset(m, "example", source="vendor", licence="CC0", path="data",
                             coverage={"rows": 1}, base_dir=tmp_path)
    assert verify_manifest(m, tmp_path) == []
    for key, value, gate in [
        ("source", None, "named_source"),
        ("licence", None, "usable_licence"),
        ("timestamps", "false", "point_in_time_timestamps"),
    ]:
        assert not admission_gate({**entry, key: value})[gate]
    assert verify_manifest(m, tmp_path, names=["absent"]) == ["absent: dataset not registered"]
    m["datasets"]["example"]["bytes"] = 4
    assert verify_manifest(m, tmp_path) == ["example: invalid or mismatched byte count"]


def test_m02_snapshot_transition_is_inclusive_without_membership_leak():
    u = PointInTimeUniverse.from_snapshots({"2020-01-01": ["A", "B"], "2020-02-01": ["B", "C"]})
    assert u.members("2020-01-31") == {"A", "B"}
    assert u.members("2020-02-01") == {"B", "C"}
    with pytest.raises(ValueError, match="duplicate normalized"):
        PointInTimeUniverse.from_snapshots({"2020-01-01": ["A"], "2020-01-01 12:00": ["C"]})


@pytest.mark.parametrize("column,value", [("close", np.inf), ("volume", np.nan), ("ticker", " ")])
def test_m03_invalid_prices_and_identity_cannot_pass_schema_or_loader(tmp_path, column, value):
    f = market_panel()
    f.loc[1, column] = value
    assert not schema_check(f)["passed"]
    path = tmp_path / "panel.csv"
    f.to_csv(path, index=False)
    with pytest.raises(ValueError, match="invalid price panel"):
        load_price_panel(path)


def test_m03_pivot_does_not_silently_choose_a_duplicate():
    f = market_panel()
    dup = pd.concat([f, f.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="unique"):
        wide_from_long(dup)


def test_m04_malformed_membership_end_not_reinterpreted_as_open(tmp_path):
    f = pd.DataFrame({"ticker": ["A"], "start": ["2020-01-01"], "end": ["not-a-date"]})
    assert not membership_check(f)["passed"]
    path = tmp_path / "membership.csv"
    f.to_csv(path, index=False)
    with pytest.raises(ValueError, match="malformed end"):
        load_membership(path)
    with pytest.raises(ValueError, match="malformed end"):
        PointInTimeUniverse.from_intervals(f)


def test_m04_explicit_mask_calendar_cannot_disagree_with_frame():
    f = pd.DataFrame(1.0, index=pd.date_range("2020-01-01", periods=4), columns=["A"])
    u = PointInTimeUniverse.from_snapshots({"2020-01-02": ["A"]})
    with pytest.raises(ValueError, match="match ordered"):
        u.mask_frame(f, dates=f.index + pd.Timedelta(days=1))
    assert np.isnan(u.mask_frame(f).iloc[0, 0])


def test_m05_vendor_comparison_excludes_mismatched_intervals():
    a = market_panel()
    b = a.drop(index=[2])
    out = cross_source_audit(a, b)
    assert out["passed"]
    assert out["compared_returns"] == 3
    assert out["per_ticker"][0]["mismatched_intervals_excluded"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        cross_source_audit(a, pd.concat([b, b.iloc[[0]]]))


def test_m06_daily_btc_sorting_and_interior_calendar_gap():
    dates = pd.date_range("2024-01-01", "2024-03-31")
    d = pd.DataFrame({
        "date": dates, "price": np.arange(len(dates)) + 100., "blocks": 144., "difficulty": 2.,
    })
    reference = btc_monthly_from_daily(d)
    pd.testing.assert_frame_equal(reference, btc_monthly_from_daily(d.sample(frac=1.0, random_state=2)))
    with pytest.raises(ValueError, match="incomplete interior"):
        btc_monthly_from_daily(d.drop(index=[40]))
    assert np.isnan(difficulty_from_hashrate(np.array([-2.]), np.array([144.]))[0])


def test_m04_legacy_synthetic_nat_string_represents_open_end(tmp_path):
    f = pd.DataFrame({"ticker": ["A"], "start": ["2020-01-01"], "end": ["NaT"]})
    assert membership_check(f)["passed"]
    assert PointInTimeUniverse.from_intervals(f).is_member("A", "2025-01-01")
    path = tmp_path / "membership.csv"
    f.to_csv(path, index=False)
    assert pd.isna(load_membership(path)["end"].iloc[0])


def test_m03_nullable_extension_volume_is_not_silently_accepted():
    f = market_panel()
    f["volume"] = pd.Series([1, 1, pd.NA, 1, 1, 1], dtype="Float64")
    assert not schema_check(f)["passed"]
