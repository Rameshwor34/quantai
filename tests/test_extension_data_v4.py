from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.coinmetrics import (
    build_crypto_panel,
    find_duplicates,
    monthly_selection,
    observed_membership,
    read_asset,
)


def _write(path, dates, price, volume, **extra):
    pd.DataFrame({"time": dates, "PriceUSD": price, "volume_reported_spot_usd_1d": volume, **extra}).to_csv(path, index=False)


def test_m121_missing_volume_is_not_observed_zero_and_duplicate_dates_rejected(tmp_path):
    p = tmp_path / "asset.csv"
    dates = pd.date_range("2020-01-01", periods=3)
    _write(p, dates, [2., 3., 4.], [10., np.nan, 0.])
    frame = read_asset(p)
    assert frame["date"].tolist() == [dates[0], dates[2]]
    assert frame["volume_usd"].tolist() == [10., 0.]
    _write(p, [dates[0], dates[0]], [2., 3.], [10., 10.])
    with pytest.raises(ValueError, match="duplicate daily"):
        read_asset(p)


def test_m122_pre_study_classification_does_not_use_post_start_prices(tmp_path):
    dates = pd.date_range("2019-09-01", "2020-05-31")
    price = np.where(dates < "2020-01-01", 5.0, 1.0)
    _write(tmp_path / "coin.csv", dates, price, 100.)
    _write(tmp_path / "coin_alt.csv", dates.append(pd.date_range("2020-06-01", "2020-06-30")), 1., 1000.)
    result = build_crypto_panel(tmp_path, start="2020-01-01", end="2020-05-31", top_n=1)
    assert result["report"]["stablecoins_dropped"] == []
    assert result["report"]["classification_cutoff"] == "2019-12-31"
    assert result["report"]["multichain_copies_dropped"] == ["coin_alt"]
    assert set(result["lineage"]["source_asset"]) == {"coin"}


def test_m122_correlation_does_not_span_missing_days():
    rng = np.random.default_rng(3)
    dates = pd.date_range("2020-01-01", periods=500, freq="2D")
    series = pd.Series(np.exp(rng.normal(0, .03, len(dates)).cumsum()), index=dates)
    assert find_duplicates({"a": series, "b": series}) == set()


def test_m123_complete_window_and_deterministic_rank_ties():
    dates = pd.date_range("2020-01-01", "2020-04-30")
    volume = pd.DataFrame({"B": 100., "A": 100., "C": 1000.}, index=dates)
    volume.loc["2020-02-15", "C"] = np.nan
    kwargs = dict(top_n=1, start=pd.Timestamp("2020-03-01"), end=pd.Timestamp("2020-03-31"))
    chosen = monthly_selection(volume, **kwargs)
    assert chosen.iloc[0].ticker == "A"
    assert chosen.iloc[0].decision_date == pd.Timestamp("2020-02-29")
    assert chosen.iloc[0].lookback_observations == 30
    pd.testing.assert_frame_equal(chosen, monthly_selection(volume[["C", "A", "B"]], **kwargs))
    changed = volume.copy()
    changed.loc["2020-03-01":, "C"] = 1e7
    pd.testing.assert_frame_equal(chosen, monthly_selection(changed, **kwargs))


def test_m124_planned_selection_is_separate_from_observed_gaps():
    dates = pd.date_range("2020-01-01", "2020-04-30")
    volume = pd.DataFrame({"A": 1.}, index=dates)
    volume.loc["2020-03-05":"2020-03-08", "A"] = np.nan
    volume.loc["2020-03-20":, "A"] = np.nan
    end = pd.Timestamp("2020-03-31")
    sel = monthly_selection(volume, top_n=1, start=pd.Timestamp("2020-03-03"), end=end)
    assert sel.iloc[0].start == pd.Timestamp("2020-03-03")
    assert sel.iloc[0].end == end
    obs = observed_membership(sel, volume, end)
    assert list(zip(obs.start, obs.end)) == [("2020-03-03", "2020-03-04"), ("2020-03-09", "2020-03-19")]


def test_m125_lineage_matches_exact_source_rows_and_units(tmp_path):
    from quantai.data.manifest import sha256_file
    dates = pd.date_range("2019-09-01", "2020-03-31")
    p = tmp_path / "coin.csv"
    _write(p, dates, 2., 100.)
    result = build_crypto_panel(tmp_path, start="2020-01-01", top_n=1)
    lineage = result["lineage"]
    assert result["panel"].equals(lineage[result["panel"].columns])
    assert lineage["source_sha256"].eq(sha256_file(p)).all()
    assert lineage["volume"].eq(50.).all()
    assert result["report"]["scheduled_member_days"] == result["report"]["observed_member_days"]


def test_m126_complete_offline_fixture_builder_registers_local_sidecars(tmp_path, monkeypatch):
    import hashlib
    import importlib.util
    import json
    import sys
    from pathlib import Path

    from quantai.data.manifest import load_manifest, verify_manifest

    spec = importlib.util.spec_from_file_location("cm_fixture_builder", Path(__file__).resolve().parents[1] / "scripts/build_coinmetrics_panels.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    data, csv = tmp_path / "data", tmp_path / "csv"
    csv.mkdir()
    dates = pd.date_range("2019-08-01", "2020-03-31")
    _write(csv / "btc.csv", dates, 100., 1e4, HashRate=1000., BlkCnt=144.)
    monkeypatch.setattr(builder, "DATA_DIR", data)
    monkeypatch.setattr(builder, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(sys, "argv", ["build_coinmetrics", "--cm-dir", str(csv), "--start", "2020-01-01",
                                     "--end", "2020-03-31", "--top-n", "1", "--offline"])
    def no_network(*args, **kwargs):
        raise AssertionError("offline fixture must not use network")
    monkeypatch.setattr(builder.requests, "get", no_network)
    assert builder.main() == 0
    manifest = load_manifest(data / "manifest.yaml")
    assert verify_manifest(manifest, data) == []
    assert "real_cm_crypto_selection" in manifest["datasets"]
    metadata = json.loads((data / "raw/real_cm/crypto_provenance.json").read_text())
    digest = metadata.pop("metadata_sha256")
    assert digest == hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    assert len(pd.read_parquet(data / "raw/real_cm/crypto_selection.parquet")) == 3
