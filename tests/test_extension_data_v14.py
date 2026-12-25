from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.crypto_completion_sensitivity import (
    aggregate_completion_sensitivity,
    completion_clock_audit,
    load_local_completion_archive,
    monthly_completion_sensitivity,
    read_completion_asset,
)


def _write(path, dates, volume, *, eod=None, alternate=None):
    raw = {"time": dates, "PriceUSD": 5., "volume_reported_spot_usd_1d": volume}
    if eod is not None:
        raw["AssetEODCompletionTime"] = eod
    if alternate is not None:
        raw["AssetCompletionTime"] = alternate
    pd.DataFrame(raw).to_csv(path, index=False)


def _epoch(dates, hours=2):
    return [(d + pd.Timedelta(days=1, hours=hours)).tz_localize("UTC").timestamp() for d in dates]


def _fixture(tmp_path):
    dates = pd.date_range("2019-11-01", "2020-03-31")
    eod = _epoch(dates)
    _write(tmp_path / "a.csv", dates, 1e3, eod=eod, alternate=eod)
    _write(tmp_path / "b.csv", dates, 100., eod=eod)
    _write(tmp_path / "c.csv", dates, 1e4)
    return load_local_completion_archive(tmp_path)


def test_m521_clock_parsing_reports_invalid_missing_before_day_end(tmp_path):
    dates = pd.date_range("2020-01-01", periods=4)
    stamps = [None, "broken", dates[2].tz_localize("UTC").timestamp(), _epoch(dates)[3]]
    p = tmp_path / "a.csv"
    _write(p, dates, [10., 10., 10., 0.], eod=stamps)
    f = read_completion_asset(p)
    assert f["eod_state"].tolist() == ["missing_completion", "invalid_completion", "before_assumed_day_end", "valid_completion"]
    assert f["eod_completion"].notna().sum() == 1
    assert f["volume_usd"].iloc[-1] == 0.
    _write(p, [dates[0], dates[0]], 10., eod=[1, 1])
    with pytest.raises(ValueError, match="duplicate daily"):
        read_completion_asset(p)


def test_m522_exact_cutoff_and_fixed_utc_month_start(tmp_path):
    dates = pd.date_range("2019-11-01", "2020-02-29")
    _write(tmp_path / "a.csv", dates, 10., eod=_epoch(dates, hours=0))
    data, _ = load_local_completion_archive(tmp_path)
    study = monthly_completion_sensitivity(data, start="2020-02-01", end="2020-02-29", top_n=1)
    row = study["ledger"].query("policy == 'completion_gate_same_window'").iloc[0]
    assert row["decision_at_utc"] == "2020-02-01T00:00:00+00:00"
    assert row["rank_end"] == pd.Timestamp("2020-01-31")
    assert row["eligibility_status"] == "eligible"
    assert row["completion_late_window_days"] == 0


def test_m523_fixed_lag_policies_no_ranking_window_shifting(tmp_path):
    data, _ = _fixture(tmp_path)
    study = monthly_completion_sensitivity(data, start="2020-02-01", end="2020-02-29", top_n=1)
    selections = study["selection"]
    assert selections.query("policy == 'date_only_baseline'").ticker.tolist() == ["C"]
    assert selections.query("policy == 'completion_gate_same_window'").empty
    assert selections.query("policy == 'completion_gate_lag_1d'").ticker.tolist() == ["A"]
    assert selections.query("policy == 'completion_gate_lag_2d'").ticker.tolist() == ["A"]
    assert selections["start"].eq(pd.Timestamp("2020-02-01")).all()
    a = study["ledger"].query("ticker == 'A' and policy == 'completion_gate_lag_1d'").iloc[0]
    assert a["rank_end"] == pd.Timestamp("2020-01-30")
    assert a["cutoff_history_observations"] >= 60
    c = study["ledger"].query("ticker == 'C' and policy == 'completion_gate_lag_1d'").iloc[0]
    assert c["eligibility_status"] == "unsupported_completion_in_rank_window"
    assert c["completion_unsupported_window_days"] == 30


def test_m524_candidate_denominator_and_distinct_member_day_coverage(tmp_path):
    data, _ = _fixture(tmp_path)
    study = monthly_completion_sensitivity(data, start="2020-02-01", end="2020-02-29", top_n=2)
    data["A"].loc[data["A"]["date"].eq("2020-02-01"), "volume_usd"] = 0.
    report = aggregate_completion_sensitivity(study, data)["policies"]
    empty = report["completion_gate_same_window"]
    assert empty["empty_months"] == 1 and empty["candidate_months"] == 3
    assert empty["observed_coverage"] is None
    lag = report["completion_gate_lag_1d"]
    assert lag["planned_member_days"] == 58 and lag["observed_member_days"] == 58
    assert lag["positive_volume_member_days"] == 57 and lag["zero_volume_member_days"] == 1
    assert lag["member_day_jaccard_vs_baseline"] == pytest.approx(1/3)


def test_m525_alt_completion_and_delay_are_not_publication_certification(tmp_path):
    dates = pd.date_range("2020-01-01", periods=3)
    _write(tmp_path / "a.csv", dates, 10., eod=_epoch(dates), alternate=_epoch(dates, hours=3))
    data, _ = load_local_completion_archive(tmp_path)
    audit = completion_clock_audit(data)
    assert audit["valid_eod_delay_hours_quantiles"]["0.5"] == 2.
    assert audit["both_completion_fields_valid"] == 3
    assert audit["completion_field_disagreements"] == 3
    assert audit["absolute_completion_field_difference_seconds_max"] == 3600.
    assert not audit["historical_price_or_volume_first_publication_verified"]


def test_m526_future_completion_mutation_and_inventory_hash(tmp_path):
    data, source = _fixture(tmp_path)
    settings = {"start": "2020-02-01", "end": "2020-02-29", "top_n": 1}
    before = monthly_completion_sensitivity(data, **settings)
    # A completion still after the frozen decision may change retrospectively; cannot affect eligibility.
    data["A"].loc[data["A"]["date"].eq("2020-01-31"), "eod_completion"] = pd.Timestamp("2020-02-20T00:00Z")
    after = monthly_completion_sensitivity(data, **settings)
    pd.testing.assert_frame_equal(before["selection"], after["selection"])
    assert source["inventory_sha256"] == load_local_completion_archive(tmp_path)[1]["inventory_sha256"]
    with (tmp_path / "a.csv").open("a", encoding="utf-8") as f:
        f.write("2020-04-01,5,10,1585879200,1585879200\n")
    assert source["inventory_sha256"] != load_local_completion_archive(tmp_path)[1]["inventory_sha256"]
