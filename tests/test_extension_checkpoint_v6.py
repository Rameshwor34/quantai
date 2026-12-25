"""End-to-end checkpoint tests on bounded pinned synthetic prefixes."""
from pathlib import Path

import pytest

from quantai.backtest import checkpoint_study as cs

PANELS = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"


def test_m207_exact_identity_and_allowlist(tmp_path):
    identity = cs.study_identity(("multi_asset",))
    assert len(identity["source_sha256"]) == 64
    assert identity["config"]["panels"]["multi_asset"] == cs.PANEL_SHA256["multi_asset"]
    assert identity["runtime"]["versions"]["numpy"]
    with pytest.raises(ValueError, match="allowlisted"):
        cs.study_identity(("unknown",))
    checkpoint = tmp_path / "study.json"
    cs.run_checkpoint_study(PANELS, checkpoint, panels=("multi_asset",), max_new_units=0)
    with pytest.raises(ValueError, match="identity mismatch"):
        cs.run_checkpoint_study(PANELS, checkpoint, panels=("crypto_majors",), max_new_units=0)


def test_m208_atomic_checkpoint_failure_preserves_previous(tmp_path, monkeypatch):
    p = tmp_path / "study.json"
    cs._atomic_write(p, {"previous": 1})
    def fail(*args):
        raise OSError("simulated replacement failure")
    monkeypatch.setattr(cs.os, "replace", fail)
    with pytest.raises(OSError):
        cs._atomic_write(p, {"new": 2})
    assert p.read_bytes() == b'{"previous":1}'
    assert not list(tmp_path.glob("*.tmp.*"))


def test_m209_budget_grid_and_tamper(tmp_path):
    p = tmp_path / "study.json"
    first = cs.run_checkpoint_study(PANELS, p, panels=("multi_asset",), max_new_units=1)
    assert first["unique_completed_units"] == 1 and not first["complete"]
    again = cs.run_checkpoint_study(PANELS, p, panels=("multi_asset",), max_new_units=0)
    assert first == again
    with pytest.raises(ValueError, match="budget"):
        cs.run_checkpoint_study(PANELS, p, panels=("multi_asset",), max_new_units=13)
    p.write_bytes(p.read_bytes().replace(b'historical_mean', b'unknown_model', 1))
    with pytest.raises(ValueError, match="checksum"):
        cs.run_checkpoint_study(PANELS, p, panels=("multi_asset",), max_new_units=1)


def test_m210_chronology_prefix_cutoff():
    long, folds = cs._prepare(PANELS, "multi_asset")
    assert long.time_idx.max() == cs.PREFIX-1
    for fold in folds:
        assert fold.train.max()+cs.HORIZON < fold.test.min()
        assert fold.test.max()+cs.HORIZON < cs.PREFIX
    record = cs._unit("multi_asset", "ridge", folds[0], long)
    assert record["train_label_end"] < record["test_start"]
    assert record["test_label_end"] < cs.PREFIX


def test_m211_resume_never_refits_completed_units(tmp_path, monkeypatch):
    checkpoint = tmp_path / "study.json"
    first = cs.run_checkpoint_study(PANELS, checkpoint, panels=("multi_asset",), max_new_units=2)
    previous = set(first["units"])
    old = cs._unit
    calls = []
    def witness(panel, model, fold, long):
        calls.append(cs._key(panel, model, fold.index))
        return old(panel, model, fold, long)
    monkeypatch.setattr(cs, "_unit", witness)
    final = cs.run_checkpoint_study(PANELS, checkpoint, panels=("multi_asset",))
    assert final["complete"] and len(calls) == 2 and not previous.intersection(calls)
    assert final["unique_completed_units"] == 4


def test_m212_interrupted_and_uninterrupted_parity(tmp_path):
    p, q = tmp_path / "interrupted.json", tmp_path / "full.json"
    cs.run_checkpoint_study(PANELS, p, panels=("equity_sectors",), max_new_units=1)
    resumed = cs.run_checkpoint_study(PANELS, p, panels=("equity_sectors",))
    full = cs.run_checkpoint_study(PANELS, q, panels=("equity_sectors",))
    assert resumed == full
    assert p.read_bytes() == q.read_bytes()
    assert resumed["complete"] and set(resumed["units"]) == set(resumed["expected_units"])
    for result in resumed["units"].values():
        assert result["test_rows"] > 0 and result["mse"] >= 0 and result["mae"] >= 0
