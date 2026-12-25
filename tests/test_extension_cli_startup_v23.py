"""Seven heavy scientific CLI entrypoints parse without installed dependencies."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research.cli_startup import SCRIPTS

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("script", SCRIPTS)
def test_stdlib_only_help_and_invalid_arguments(script, tmp_path):
    env = os.environ.copy()
    env["QUANTAI_DATA_DIR"] = str(tmp_path / "no-local-data")
    env["QUANTAI_ARTIFACTS_DIR"] = str(tmp_path / "no-local-artifacts")
    command = [sys.executable, "-I", "-S", "-B", str(ROOT / "scripts" / script)]
    help_result = subprocess.run([*command, "--help"], cwd=tmp_path, env=env,
                                 capture_output=True, timeout=15)
    assert help_result.returncode == 0 and b"usage:" in help_result.stdout
    assert not help_result.stderr
    invalid = subprocess.run([*command, "--no-such-quantai-option"], cwd=tmp_path, env=env,
                             capture_output=True, timeout=15)
    assert invalid.returncode == 2 and b"error:" in invalid.stderr and b"Traceback" not in invalid.stderr
    assert not list(tmp_path.iterdir())


def test_btcx_policy_bound_rejected_before_dependencies(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-S", "-B",
                             str(ROOT / "scripts/audit_btcx_policy.py"), "--max-nodes-per-step", "0"],
                            cwd=tmp_path, capture_output=True, timeout=15)
    assert result.returncode == 2 and b"allows 1-200" in result.stderr


def test_checkpoint_help_choices_match_engine():
    import runpy

    from quantai.backtest.execution_study import PANEL_SHA256

    mod = runpy.run_path(str(ROOT / "scripts/run_checkpoint_study.py"))
    assert mod["PANEL_CHOICES"] == tuple(PANEL_SHA256)
