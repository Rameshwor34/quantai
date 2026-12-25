from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from quantai.data.equity_reconstruction_audit import audit_reconstruction


def _builder():
    spec = importlib.util.spec_from_file_location("offline_equity", Path(__file__).resolve().parents[1] / "scripts/build_real_panels.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fixture(tmp_path):
    source = tmp_path / "source"
    cache = source / "raw/yahoo_cache"
    cache.mkdir(parents=True)
    history = source / "open"
    history.mkdir()
    (history / "sp500_history_fja05680.csv").write_text('date,tickers\n2020-01-01,"A,B"\n2020-01-03,"A,B"\n')
    dates = pd.date_range("2020-01-01", "2020-01-04")
    pd.DataFrame({"date": dates, "close": [1., 2., 3., 99.], "volume": 1.}).to_parquet(cache / "A_2020-01-01_2020-01-04.parquet", index=False)
    pd.DataFrame(columns=["date", "close", "volume"]).to_parquet(cache / "B_2020-01-01_2020-01-04.parquet", index=False)
    return source, cache


def _args(source, output, end="2020-01-03"):
    return ["build", "--offline", "--source-data-dir", str(source), "--validation-dir", str(output),
            "--start", "2020-01-01", "--end", end, "--cache-end", "2020-01-04", "--workers", "1"]


def test_m241_offline_cache_miss_cannot_call_network(tmp_path, monkeypatch):
    builder = _builder()
    monkeypatch.setattr(builder.requests, "get", lambda *a, **k: pytest.fail("network called"))
    with pytest.raises(RuntimeError, match="network disabled"):
        builder.yahoo_daily("A", date(2020, 1, 1), date(2020, 1, 2), offline=True, cache_dir=tmp_path / "absent")
    assert not (tmp_path / "absent").exists()


def test_m242_wider_cache_explicit_trim_and_window_admission(tmp_path):
    builder = _builder()
    _, cache = _fixture(tmp_path)
    out = builder.yahoo_daily("A", date(2020, 1, 1), date(2020, 1, 3), offline=True,
                              cache_dir=cache, cache_end=date(2020, 1, 4))
    assert len(out) == 3 and out.close.iloc[-1] == 3
    with pytest.raises(RuntimeError, match="must cover"):
        builder.yahoo_daily("A", date(2020, 1, 1), date(2020, 1, 5), offline=True,
                            cache_dir=cache, cache_end=date(2020, 1, 4))


def test_m243_missing_cache_and_membership_boundary_fail_before_output(tmp_path, monkeypatch):
    builder = _builder()
    source, cache = _fixture(tmp_path)
    out = tmp_path / "validation"
    monkeypatch.setattr(sys, "argv", _args(source, out, end="2020-01-04"))
    with pytest.raises(ValueError, match="outside known"):
        builder.main()
    assert not out.exists()
    (cache / "B_2020-01-01_2020-01-04.parquet").unlink()
    monkeypatch.setattr(sys, "argv", _args(source, out))
    with pytest.raises(SystemExit, match="preflight failed"):
        builder.main()
    assert not out.exists()


def test_m244_full_offline_reconstruction_candidate_coverage_and_audit(tmp_path, monkeypatch):
    builder = _builder()
    source, cache = _fixture(tmp_path)
    out = tmp_path / "validation"
    monkeypatch.setattr(builder.requests, "get", lambda *a, **k: pytest.fail("network called"))
    monkeypatch.setattr(sys, "argv", _args(source, out))
    assert builder.main() == 0
    report = audit_reconstruction(out, source)
    assert report["status"] == "admitted_local_reconstruction"
    assert report["candidate_tickers"] == 2
    assert report["priced_tickers"] == 1
    assert report["coverage"][0]["member_slots"] == 6
    assert report["coverage"][0]["priced_slots"] == 3
    assert report["cache_window"]["requested_window_trimmed"]
    assert report["cache_window"]["empty_cache_entries"] == 1
    assert not report["cache_window"]["provider_absence_verified"]
    assert not report["independent_issuer_identity_verified"]
    with pytest.raises(SystemExit, match="fresh directory"):
        builder.main()


def test_m245_source_hash_audit_detects_original_cache_tamper(tmp_path, monkeypatch):
    builder = _builder()
    source, cache = _fixture(tmp_path)
    out = tmp_path / "validation"
    monkeypatch.setattr(sys, "argv", _args(source, out))
    assert builder.main() == 0
    with (cache / "A_2020-01-01_2020-01-04.parquet").open("ab") as fh:
        fh.write(b"changed")
    with pytest.raises(ValueError, match="source snapshot verification"):
        audit_reconstruction(out, source)


def test_m246_old_panel_comparison_respects_requested_window(tmp_path, monkeypatch):
    builder = _builder()
    source, _ = _fixture(tmp_path)
    out = tmp_path / "validation"
    monkeypatch.setattr(sys, "argv", _args(source, out))
    assert builder.main() == 0
    old = tmp_path / "old.parquet"
    pd.DataFrame({"date": pd.date_range("2020-01-01", "2020-01-04"), "ticker": "A",
                  "close": [1., 2., 3., 99.], "volume": 1.}).to_parquet(old, index=False)
    result = audit_reconstruction(out, source, old_panel=old)
    assert result["old_observational_comparison"] == {"original_rows": 4, "same_window_rows": 3,
                                                       "same_window_tickers": 1, "new_minus_old_same_window_rows": 0}
