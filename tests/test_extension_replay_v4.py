"""Replay receipt and date-matched comparison regression witnesses."""

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from quantai.research.campaign_compare import compare_campaign_market
from quantai.research.replay import ReplaySpec, execute_job, sha256_file, verify_replay


@pytest.fixture
def job(tmp_path):
    repo, data = tmp_path / "repo", tmp_path / "data"
    (repo / "scripts").mkdir(parents=True)
    (data / "raw/synthetic").mkdir(parents=True)
    (data / "raw/synthetic/btc_monthly.parquet").write_bytes(b"fixture")
    (repo / ".gitignore").write_text("artifacts/\n", encoding="utf-8")
    (repo / "requirements.lock").write_text("fixture", encoding="utf-8")
    script = repo / "scripts/run_mine.py"
    script.write_text("import os,pathlib\np=pathlib.Path(os.environ['QUANTAI_ARTIFACTS_DIR'])\n(p/'readings.json').write_text('{}')\n",
                      encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "fixture"], cwd=repo, check=True)
    return repo, data


def test_complete_and_independent_pin(job):
    repo, data = job
    folder, receipt = execute_job(repo, data, ReplaySpec("mine", "synthetic"), "witness")
    digest = sha256_file(folder / "replay_receipt.json")
    result = verify_replay(folder, expected_sha256=digest, data_dir=data)
    assert result["postrun_source_verified"] and result["independently_pinned"]
    assert result["current_inputs_match"] and receipt["status"] == "complete"
    with pytest.raises(ValueError, match="pinned"):
        verify_replay(folder, expected_sha256="1"*64)
    (data / "raw/synthetic/btc_monthly.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="input bytes"):
        verify_replay(folder, data_dir=data)


def test_mutated_plan_refused(job):
    repo, data = job
    folder, _ = execute_job(repo, data, ReplaySpec("mine", "synthetic"), "witness")
    path = folder / "replay_receipt.json"
    receipt = json.loads(path.read_text())
    receipt["plan"]["revision"] = "a"*40
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="plan"):
        verify_replay(folder)


def test_invalid_complete_state_refused(job):
    repo, data = job
    folder, _ = execute_job(repo, data, ReplaySpec("mine", "synthetic"), "witness")
    path = folder / "replay_receipt.json"
    receipt = json.loads(path.read_text())
    receipt["returncode"] = 1
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="completed"):
        verify_replay(folder)


def test_child_mutates_tracked_checkout(job):
    repo, data = job
    script = repo / "scripts/run_mine.py"
    with script.open("a", encoding="utf-8") as out:
        out.write("pathlib.Path('requirements.lock').write_text('changed')\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "mutation fixture"], cwd=repo, check=True)
    folder, receipt = execute_job(repo, data, ReplaySpec("mine", "synthetic"), "witness")
    assert receipt["status"] == "failed" and not receipt["source_unchanged"]
    assert verify_replay(folder)["status"] == "failed"


def create_panel(folder, dates, data="synthetic"):
    folder.mkdir()
    summary = {"data": data, "git_commit": "1234567", "markets": {"equities": {
        "eval_days": len(dates), "eval_start": str(dates[0].date()),
        "eval_end": str(dates[-1].date()), "periods_per_year": 252}}}
    (folder / "campaign_summary.json").write_text(json.dumps(summary))
    daily = np.arange(len(dates))*.001 - .002
    pd.DataFrame({"ridge|pit|pwf|5|42": daily, "buy_and_hold|pit|pwf|5|42": daily,
                  "buy_and_hold|pit|kfold|5|42": daily}, index=dates).to_parquet(folder / "trial_net_equities.parquet")


def test_matched_calendar_and_baseline_alias(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    create_panel(a, pd.date_range("2020-01-01", periods=8))
    create_panel(b, pd.date_range("2020-01-03", periods=8))
    result = compare_campaign_market(a, b, "equities")
    assert result["common_observations"] == 6
    assert result["common_start"] == "2020-01-03" and result["common_end"] == "2020-01-08"
    assert result["matched_distinct_configs"] == 2 and result["baseline_aliases_excluded"] == 1
    assert all(r["mean_absolute_daily_return_delta"] == pytest.approx(.002) for r in result["comparisons"])


def test_mixed_data_rejected(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    create_panel(a, pd.date_range("2020-01-01", periods=8))
    create_panel(b, pd.date_range("2020-01-01", periods=8), "real")
    with pytest.raises(ValueError, match="different data"):
        compare_campaign_market(a, b, "equities")
