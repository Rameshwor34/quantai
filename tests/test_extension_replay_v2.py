"""Executable witnesses for pinned experiment plans and honest outcome comparison."""

from __future__ import annotations

import json
import subprocess

import pytest

from quantai.research.replay import (
    ReplaySpec,
    compare_results,
    execute_job,
    job_definition,
    make_plan,
    verify_replay,
)


@pytest.fixture
def frozen_fixture(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    data = tmp_path / "data"
    source = data / "raw" / "synthetic"
    source.mkdir(parents=True)
    (source / "btc_monthly.parquet").write_bytes(b"toy input")
    (repo / "scripts").mkdir()
    (repo / "scripts" / "run_mine.py").write_text(
        chr(10).join([
            "import os,pathlib,json",
            "out=pathlib.Path(os.environ['QUANTAI_ARTIFACTS_DIR'])",
            "(out/'readings.json').write_text(json.dumps({'score':1.5}))",
        ]), encoding="utf-8")
    (repo / "requirements.lock").write_text("toy==1", encoding="utf-8")
    (repo / ".gitignore").write_text("artifacts/" + chr(10), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "fixture"], cwd=repo, check=True)
    return repo, data


def test_m77_plan_pins_commit_lock_and_input_content(frozen_fixture):
    repo, data = frozen_fixture
    spec = ReplaySpec("mine", "synthetic")
    first = make_plan(repo, data, spec)
    assert len(first["revision"]) == 40
    assert first["inputs"]["raw/synthetic/btc_monthly.parquet"]["bytes"] == 9
    (data / "raw/synthetic/btc_monthly.parquet").write_bytes(b"new input")
    second = make_plan(repo, data, spec)
    assert first["inputs"] != second["inputs"]
    (repo / "untracked.txt").write_text("dirty", encoding="utf-8")
    with pytest.raises(ValueError, match="clean"):
        make_plan(repo, data, spec)


def test_m77_real_replay_requires_earlier_trial_count_and_reopen_notice():
    with pytest.raises(ValueError, match="prior trials"):
        job_definition(ReplaySpec("campaign", "real", ("equities",)))
    args, inputs = job_definition(ReplaySpec("campaign", "real", ("equities",), 216, "all earlier runs observed"))
    assert "--holdout-reopened" in args
    assert inputs == ["raw/real/equities_panel.parquet", "raw/real/equities_membership.parquet"]
    with pytest.raises(ValueError, match="crypto only"):
        job_definition(ReplaySpec("campaign", "real_cm", ("equities",), 216, "replayed"))


def test_m78_run_creates_receipt_and_never_overwrites(frozen_fixture):
    repo, data = frozen_fixture
    spec = ReplaySpec("mine", "synthetic")
    folder, receipt = execute_job(repo, data, spec, "test-run", timeout_seconds=30)
    assert receipt["status"] == "complete" and receipt["input_bytes_unchanged"]
    assert verify_replay(folder)["verified"]
    with pytest.raises(FileExistsError):
        execute_job(repo, data, spec, "test-run", timeout_seconds=30)
    (folder / "readings.json").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="receipt"):
        verify_replay(folder)


def test_m78_bad_job_id_refused(frozen_fixture):
    repo, data = frozen_fixture
    with pytest.raises(ValueError, match="job ID"):
        execute_job(repo, data, ReplaySpec("mine", "synthetic"), "../overwrite")


def test_m79_comparison_distinguishes_decisions_from_numeric_changes(tmp_path):
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir()
    after.mkdir()
    a = {"verdict": False, "score": 1.5, "curve": [1, 2], "old": 42}
    b = {"verdict": True, "score": 0.9, "curve": [2, 3, 4], "new": 1}
    (before / "hypotheses.json").write_text(json.dumps(a), encoding="utf-8")
    (after / "hypotheses.json").write_text(json.dumps(b), encoding="utf-8")
    out = compare_results(before, after)["results"]["hypotheses.json"]
    assert out["changed_decisions"] == 1 and out["changed_numeric"] == 2
    assert out["added_fields"] == out["removed_fields"] == 1
