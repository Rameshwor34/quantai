from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.equities import Choice, splice_periods
from quantai.data.equity_provenance import (
    lineage_digest,
    membership_window,
    selected_lineage,
    source_fingerprints,
    validate_lineage,
    verify_source_fingerprints,
    yahoo_adjusted_frame,
)


def _sample(dates, closes):
    return pd.DataFrame({"date": dates, "close": closes, "volume": 1.0})


def test_m81_membership_cutoff_is_explicit_not_publication_validation():
    history = pd.DataFrame({"date": pd.to_datetime(["2020-01-01", "2020-02-01"])})
    with pytest.raises(ValueError, match="outside known"):
        membership_window(history, "2020-01-01", "2020-02-02")
    result = membership_window(history, "2020-01-01", "2020-02-02", "2020-02-03")
    assert result["known_through_basis"] == "caller_declared"
    assert not result["historical_publication_latency_verified"]


def test_m82_yahoo_requires_adjusted_prices_and_preserves_exchange_zone():
    date = pd.Timestamp("2020-01-02 01:00", tz="UTC")
    result = {"timestamp": [int(date.timestamp())],
              "meta": {"exchangeTimezoneName": "America/New_York"},
              "indicators": {"quote": [{"close": [100.], "volume": [2.]}]}}
    with pytest.raises(ValueError, match="lacks adjusted"):
        yahoo_adjusted_frame(result, "2020-01-01", "2020-01-02")
    result["indicators"]["adjclose"] = [{"adjclose": [80.]}]
    frame = yahoo_adjusted_frame(result, "2020-01-01", "2020-01-02")
    assert frame.loc[0, "close"] == 80
    assert frame.loc[0, "date"] == pd.Timestamp("2020-01-01")
    assert frame.loc[0, "price_basis"] == "provider_adjusted_close"
    assert frame.loc[0, "exchange_timezone"] == "America/New_York"


def test_m83_reused_symbol_lineage_keeps_source_close_and_seam():
    dates = pd.date_range("2020-03-01", periods=5)
    combined = splice_periods("IR", {"TT": _sample(dates, [1., 2., 3., 4., 5.]),
                                     "IR": _sample(dates, [10., 20., 30., 40., 50.])})
    lineage, _ = selected_lineage("IR", "IR", combined, None, Choice("primary", "x"), [(dates[0], None)])
    assert lineage["source_close"].tolist() == [1., 2., 30., 40., 50.]
    assert lineage["source_id"].tolist() == ["yahoo:TT", "yahoo:TT", "yahoo:IR", "yahoo:IR", "yahoo:IR"]
    assert lineage["price_basis"].eq("legacy_cache_basis_unverified").all()
    assert lineage.loc[2, "seam_return_assumed"]


def test_m84_conflicts_are_only_inside_member_spell_and_informative_agreement():
    dates = pd.date_range("2020-01-01", periods=8)
    a = _sample(dates, [100., 150., 151., 300., 301., 302., 500., 501.])
    b = _sample(dates, [100., 101., 102., 103., 104., 105., 106., 107.])
    spans = [(dates[2], dates[4]), (dates[6], dates[7])]
    lineage, records = selected_lineage("A", "A", a, b, Choice("primary", "x", 0.98, 60), spans)
    assert [r["date"] for r in records] == ["2020-01-04"]
    assert lineage["vendor_conflict_assumed"].sum() == 1
    assert lineage.loc[3, "vendor_conflict_return"] > 0.5
    assert lineage.loc[3, "close"] == pytest.approx(lineage.loc[2, "close"])
    _, none = selected_lineage("A", "A", a, b, Choice("primary", "x", None, 60), spans)
    assert none == []


def test_m85_source_inventory_canonical_digest_and_tamper(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"a")
    b.write_bytes(b"")
    files = {"b": b, "a": a}
    inventory = source_fingerprints(files, tmp_path)
    assert list(inventory) == ["a", "b"]
    assert inventory["b"]["bytes"] == 0
    assert lineage_digest(inventory) == lineage_digest(source_fingerprints({"a": a, "b": b}, tmp_path))
    assert verify_source_fingerprints(inventory, tmp_path) == []
    a.write_bytes(b"z")
    assert verify_source_fingerprints(inventory, tmp_path) == ["a: source bytes changed"]
    b.unlink()
    assert verify_source_fingerprints(inventory, tmp_path)[1] == "b: missing or outside base"


def test_m86_lineage_one_to_one_and_canonical_value_checks():
    dates = pd.date_range("2020-01-01", periods=3)
    lineage, _ = selected_lineage("A", "A", _sample(dates, [1., 2., 3.]), None,
                                  Choice("primary", "x"), [(dates[0], None)])
    panel = lineage[["date", "ticker", "close", "volume"]].copy()
    assert validate_lineage(panel, lineage)["rows"] == 3
    with pytest.raises(ValueError, match="keys must match"):
        validate_lineage(panel, lineage.iloc[::-1])
    panel.loc[1, "close"] += 1
    with pytest.raises(ValueError, match="closes must match"):
        validate_lineage(panel, lineage)

def test_m86_builder_persists_and_registers_local_sidecars(tmp_path, monkeypatch):
    import importlib.util
    import json
    import sys
    from pathlib import Path

    from quantai.data.manifest import load_manifest, verify_manifest

    spec = importlib.util.spec_from_file_location("controlled_equity_builder", Path(__file__).resolve().parents[1] / "scripts/build_real_panels.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    data = tmp_path / "data"
    cache = data / "raw/yahoo_cache"
    cache.mkdir(parents=True)
    history = data / "history.csv"
    history.write_text("date,tickers\n2020-01-01,A\n2020-01-03,A\n")
    monkeypatch.setattr(builder, "HISTORY", history)
    monkeypatch.setattr(builder, "DATA_DIR", data)
    monkeypatch.setattr(builder, "CACHE", cache)
    monkeypatch.setattr(builder, "OUT", data / "raw/real")
    monkeypatch.setattr(builder, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(sys, "argv", ["build_real_panels.py", "--start", "2020-01-01", "--end", "2020-01-03", "--workers", "1"])
    dates = pd.date_range("2020-01-01", periods=3)
    _sample(dates, [1., 2., 3.]).to_parquet(cache / "A_2020-01-01_2020-01-03.parquet", index=False)
    def no_network(*args, **kwargs):
        raise AssertionError("fixture build must use existing cache")
    monkeypatch.setattr(builder.requests, "get", no_network)
    assert builder.main() == 0
    source = pd.read_parquet(builder.OUT / "equities_provenance.parquet")
    result = pd.read_parquet(builder.OUT / "equities_panel.parquet")
    assert source["source_id"].tolist() == ["yahoo:A"] * 3
    assert validate_lineage(result, source)["rows"] == 3
    metadata = json.loads((builder.OUT / "equities_provenance.json").read_text())
    digest = metadata.pop("metadata_sha256")
    assert digest == lineage_digest(metadata)
    assert verify_source_fingerprints(metadata["inputs"], data) == []
    manifest = load_manifest(data / "manifest.yaml")
    assert "real_equities_provenance_v1" in manifest["datasets"]
    assert verify_manifest(manifest, data) == []
