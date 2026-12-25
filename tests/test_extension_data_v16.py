from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

from quantai.data.equity_membership_vintage import (
    agreement_summary,
    asof_membership_sets,
    audit_membership_vintages,
    conditional_price_coverage,
    transition_summary,
)


def _history():
    return pd.DataFrame({"date": pd.to_datetime(["2020-01-01", "2020-01-03", "2020-01-05"]),
                         "members": [frozenset(["A", "B"]), frozenset(["A", "C"]), frozenset(["A", "C"])]})


def test_m601_asof_requires_common_effective_coverage_and_unique_dates():
    dates = pd.date_range("2020-01-01", "2020-01-05")
    result = asof_membership_sets(_history(), dates)
    assert result == [{"A", "B"}, {"A", "B"}, {"A", "C"}, {"A", "C"}, {"A", "C"}]
    with pytest.raises(ValueError, match="exceeds effective"):
        asof_membership_sets(_history(), pd.date_range("2020-01-01", "2020-01-06"))
    malformed = pd.concat([_history(), _history().iloc[-1:]], ignore_index=True)
    with pytest.raises(ValueError, match="snapshot dates"):
        asof_membership_sets(malformed, dates)


def test_m602_exact_directional_disagreement_no_alias_guess():
    cal = pd.date_range("2020-01-01", periods=3)
    current = [{"A", "BRK.B"}, {"A", "B"}, {"A"}]
    archive = [{"A", "BRK-B"}, {"A", "B"}, {"A", "C"}]
    report = agreement_summary(current, archive, cal)["overall"]
    assert report["exact_agreement_sessions"] == 1
    assert report["current_only_slots"] == 1 and report["archived_only_slots"] == 2
    assert report["intersection_member_slots"] == 4
    assert report["union_member_slots"] == 7
    assert report["pooled_membership_jaccard"] == pytest.approx(4/7)


def test_m603_unique_event_offsets_and_ambiguous_repeated_transitions():
    cal = pd.date_range("2020-01-01", periods=7)
    a = [{"A", "X"}, {"A", "X"}, {"A", "Y"}, {"A", "Y"}, {"A", "X"}, {"A", "X"}, {"A", "Z"}]
    b = [{"A", "X"}, {"A", "Y"}, {"A", "Y"}, {"A", "X"}, {"A", "X"}, {"A", "Z"}, {"A", "Z"}]
    report = transition_summary(a, b, cal)
    assert report["current_events"] == report["archived_events"] == 6
    assert report["exact_matched_events"] == 0
    assert report["ambiguous_ticker_direction_groups_unpaired"] == 1
    assert report["unambiguous_unmatched_timing_pairs"] == 4
    assert report["archived_minus_current_observed_session_offsets"]["archived_earlier"] == 4
    same = transition_summary(a, a, cal)
    assert same["exact_matched_events"] == 6
    assert same["unambiguous_unmatched_timing_pairs"] == 0


def test_m604_exact_conditional_union_intersection_and_unpriced_denominators():
    cal = pd.date_range("2020-01-01", periods=2)
    a = [{"A", "B"}, {"A", "B"}]
    b = [{"A", "C"}, {"A", "B"}]
    prices = pd.DataFrame({"date": [cal[0], cal[1], cal[1]], "ticker": ["A", "A", "B"], "close": [1., 2., 3.],
                           "volume": [1., 0., 1.]})
    report = conditional_price_coverage(a, b, cal, prices)["overall"]
    assert report["union"]["expected_member_slots"] == 5
    assert report["union"]["priced_member_slots"] == 3
    assert report["intersection"]["expected_member_slots"] == 3
    assert report["intersection"]["price_coverage"] == 1.
    assert report["intersection"]["zero_reported_volume_slots"] == 1
    assert report["current_only"]["price_coverage"] == report["archived_only"]["price_coverage"] == 0.
    with pytest.raises(ValueError, match="duplicate"):
        conditional_price_coverage(a, b, cal, pd.concat([prices, prices.iloc[:1]]))


def _reconstruction(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("controlled_equity_builder", Path(__file__).resolve().parents[1] / "scripts/build_real_panels.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    source = tmp_path / "source"
    cache = source / "raw/yahoo_cache"
    cache.mkdir(parents=True)
    history = source / "open"
    history.mkdir()
    (history / "sp500_history_fja05680.csv").write_text('date,tickers\n2020-01-01,"A,B"\n2020-01-03,"A,B"\n')
    archive = history / "archive.csv"
    archive.write_text('date,tickers\n2020-01-01,"A,C"\n2020-01-02,"A,C"\n')
    dates = pd.date_range("2020-01-01", "2020-01-03")
    pd.DataFrame({"date": dates, "close": [1., 2., 3.], "volume": [1., 0., 1.]}).to_parquet(cache / "A_2020-01-01_2020-01-03.parquet", index=False)
    pd.DataFrame(columns=["date", "close", "volume"]).to_parquet(cache / "B_2020-01-01_2020-01-03.parquet", index=False)
    out = tmp_path / "validation"
    monkeypatch.setattr(sys, "argv", ["build", "--offline", "--source-data-dir", str(source), "--validation-dir", str(out),
                                     "--start", "2020-01-01", "--end", "2020-01-03", "--workers", "1"])
    assert builder.main() == 0
    return out, source, archive


def test_m605_complete_local_reconstruction_comparison_strict_shared_cutoff(tmp_path, monkeypatch):
    out, source, archive = _reconstruction(tmp_path, monkeypatch)
    result = audit_membership_vintages(out, source, archive)
    assert result["common_effective_window"]["last_observed_session"] == "2020-01-02"
    assert result["common_effective_window"]["calendar_sessions"] == 2
    assert result["vintages"]["current"]["reconstruction_pinned"]
    assert not result["vintages"]["archived"]["reconstruction_pinned"]
    assert not result["independent_membership_truth_verified"]
    assert result["coverage"]["overall"]["archived_only"]["price_coverage"] == 0.
    assert result == audit_membership_vintages(out, source, archive)


def test_m606_manifest_or_source_tamper_rejected(tmp_path, monkeypatch):
    out, source, archive = _reconstruction(tmp_path, monkeypatch)
    path = source / "open/sp500_history_fja05680.csv"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="source snapshot gate"):
        audit_membership_vintages(out, source, archive)
