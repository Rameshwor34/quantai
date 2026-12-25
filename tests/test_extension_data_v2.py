from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from yaml.representer import RepresenterError

from quantai.data.equities import choose_series, neutralise_conflicts, return_agreement, splice_periods
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, verify_manifest
from quantai.data.pit import PointInTimeUniverse
from quantai.data.sp500 import members_on, membership_intervals, read_history


def test_m41_snapshot_cutoff_excludes_later_changes(tmp_path):
    path = tmp_path / "history.csv"
    path.write_text('date,tickers\n2020-01-01,"A,B"\n2020-03-01,"A,C"\n')
    history = read_history(path)
    out = membership_intervals(history, end="2020-02-29")
    assert set(out.ticker) == {"A", "B"}
    assert set(out.end) == {"2020-02-29"}
    with pytest.raises(ValueError, match="beyond"):
        members_on(history, "2020-03-01", known_through="2020-02-29")
    assert membership_intervals(history, end="2019-12-30").empty


@pytest.mark.parametrize("content", [
    'date,tickers\n2020-01-01,"A,A"\n',
    'date,tickers\n2020-01-01,A\n2020-01-01,B\n',
    'date,tickers\n2020-01-01T12:00:00,A\n',
])
def test_m41_malformed_history_is_rejected(tmp_path, content):
    path = tmp_path / "history.csv"
    path.write_text(content)
    with pytest.raises(ValueError):
        read_history(path)


def test_m42_exact_coverage_catches_unsampled_day_and_missing_ticker():
    idx = pd.bdate_range("2020-01-01", "2020-12-31")
    universe = PointInTimeUniverse.from_snapshots({idx[0]: ["A", "B"]})
    panel = pd.DataFrame({"A": 10.0}, index=idx)
    panel.iloc[1, 0] = np.nan
    reported = universe.coverage_report(panel)["2020"]
    assert reported["sessions"] == len(idx)
    assert reported["member_slots"] == len(idx) * 2
    assert reported["present_slots"] == len(idx) - 1
    assert reported["missing_tickers"] == 2
    assert PointInTimeUniverse().coverage_report(panel)["2020"]["coverage_pct"] is None


def test_m43_return_overlap_excludes_mismatched_adjacent_sessions():
    dates = pd.date_range("2020-01-01", periods=7)
    a = pd.Series([100., 103., 101., 106., 102., 110., 105.], index=dates)
    b = a.drop(dates[2])
    assert return_agreement(a, b)[1] == 4
    choice = choose_series(a, a, [(dates[0], dates[2]), (dates[4], dates[-1])])
    assert choice.overlap == 4
    assert "unverified" in choice.reason


def test_m44_conflict_diagnostics_distinguish_assumption_from_observation():
    dates = pd.date_range("2020-01-01", periods=5)
    a = pd.Series([100., 101., 160., 161., 162.], index=dates)
    b = pd.Series([100., 101., 102., 103., 104.], index=dates)
    fixed, records = neutralise_conflicts(a, b)
    assert records[0]["previous_date"] == "2020-01-02"
    assert records[0]["assumed_return"] == 0.0
    assert records[0]["return_kept"] > 0.5
    assert fixed.pct_change().iloc[2] == pytest.approx(0.0)
    assert records[0]["treatment"] == "unresolved_vendor_conflict_zero_sensitivity"
    assert neutralise_conflicts(a, b.drop(dates[1]))[1] == []
    with pytest.raises(ValueError):
        neutralise_conflicts(a, b, tol=float("nan"))


def test_m45_duplicate_manifest_keys_rejected(tmp_path):
    p = tmp_path / "m.yaml"
    p.write_text("datasets:\n  a: {source: x, source: y}\n")
    with pytest.raises(ValueError, match="duplicate manifest key"):
        load_manifest(p)


def test_m45_failed_serialization_preserves_manifest_and_diagnostics(tmp_path):
    p = tmp_path / "m.yaml"
    p.write_text("datasets: {}\n")
    with pytest.raises(RepresenterError):
        save_manifest({"datasets": {}, "bad": object()}, p)
    assert p.read_text() == "datasets: {}\n"
    assert list(tmp_path.iterdir()) == [p]
    raw = tmp_path / "raw.csv"
    raw.write_text("x")
    m = {"datasets": {}}
    entry = register_dataset(m, "z", source="source", licence="CC0", path="raw.csv",
                             coverage={"rows": 1}, base_dir=tmp_path)
    entry["rows"] = True
    entry["synthetic"] = "false"
    m["datasets"]["a"] = {"path": ""}
    issues = verify_manifest(m, tmp_path)
    assert issues[0].startswith("a:")
    assert "z: invalid row count" in issues
    assert "z: invalid synthetic flag" in issues


def test_m46_splice_records_instrument_identity_and_assumption():
    dates = pd.date_range("2020-03-01", periods=5)
    tt = pd.DataFrame({"date": dates, "close": [1., 2., 3., 4., 5.]})
    ir = pd.DataFrame({"date": dates, "close": [10., 20., 30., 40., 50.]})
    out = splice_periods("IR", {"TT": tt.iloc[::-1], "IR": ir})
    assert list(out["source_symbol"]) == ["TT", "TT", "IR", "IR", "IR"]
    assert list(out["identity_seam"]) == [False, False, True, False, False]
    assert out.loc[2, "seam_return_assumed"]
    assert out["close"].pct_change().iloc[2] == pytest.approx(0)
    duplicated = pd.concat([tt, tt.iloc[:1]])
    with pytest.raises(ValueError, match="duplicate source"):
        splice_periods("IR", {"TT": duplicated, "IR": ir})
