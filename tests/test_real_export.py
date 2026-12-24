"""Public export of the real-data studies: aggregates only, and nothing invented when a study is missing."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def export(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("export_web_data", ROOT / "scripts" / "export_web_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "ARTIFACTS_DIR", tmp_path)
    return mod


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def test_no_studies_gives_none(export):
    assert export.real_data_summary() is None


def test_missing_market_is_absent_not_filled_in(export, tmp_path):
    _write(tmp_path / "real_cm" / "campaign_summary.json",
           {"markets": {"crypto": {"n_assets": 79}}, "protocol": {"trials_logged": 216, "prior_trials_counted": 216}})
    out = export.real_data_summary()
    assert list(out["markets"]) == ["crypto"]
    assert out["markets"]["crypto"]["prior_trials"] == 216
    assert out["elliptic"] is None and out["H4"] is None


def test_reopened_holdout_is_disclosed_and_daily_series_stay_private(export, tmp_path):
    base = tmp_path / "real_cm"
    _write(base / "campaign_summary.json", {"markets": {"crypto": {"n_assets": 2}}})
    _write(base / "holdout.json", {"markets": {"crypto": {
        "start": "a", "end": "b", "opened_once": False, "reopened_reason": "bug fix",
        "equity": {"dates": ["2025-01-01"], "net": [1.0]},
        "models": {"ridge": {"net_sharpe": 0.1, "daily": [0.01]}}}}})
    hold = export.real_data_summary()["markets"]["crypto"]["holdout"]
    assert hold["opened_once"] is False and hold["reopened_reason"] == "bug fix"
    assert "equity" not in hold and "daily" not in hold["models"]["ridge"]


def test_elliptic_export_has_metrics_only(export, tmp_path):
    base = tmp_path / "real_elliptic"
    _write(base / "btcx_metrics.json", {"leaderboard": [], "per_step": {}, "nodes": [1, 2], "edges": [[1, 2]]})
    _write(base / "hypotheses.json", {"H3": {"rejected": False}})
    assert set(export.real_data_summary()["elliptic"]) == {"leaderboard", "per_step", "H3"}
