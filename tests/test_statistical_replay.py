"""The replay audit is tested against small fabricated artifacts, not real prices."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SPEC = importlib.util.spec_from_file_location("audit_statistical_inputs", Path(__file__).resolve().parents[1] / "scripts" / "audit_statistical_inputs.py")
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def make_panels(folder):
    rng = np.random.default_rng(5)
    idx = pd.date_range("2020-01-01", periods=80)
    cols = [f"{m}|pit|pwf|5|42" for m in (*AUDIT.MODELS, "one_over_n")]
    net = pd.DataFrame(rng.normal(0.001, 0.01, (len(idx), len(cols))), index=idx, columns=cols)
    turn = pd.DataFrame(0.1, index=idx, columns=cols)
    for field, frame in (("net", net), ("gross", net + 0.00005), ("turnover", turn)):
        frame.to_parquet(folder / f"trial_{field}_equities.parquet")
    return net


def test_replay_recognises_complete_panels(tmp_path):
    make_panels(tmp_path)
    result = AUDIT.audit_return_panel(tmp_path / "trial_net_equities.parquet", draws=30, blocks=4)
    assert result["complete_aligned_panels"]
    assert result["observations"] == 80
    assert result["configurations"] == 5
    assert result["honest_pbo"]["n_splits"] == 6
    assert len(result["h1_ci"]) == 2


def test_replay_rejects_unmatched_companion_calendar(tmp_path):
    net = make_panels(tmp_path)
    net.index += pd.Timedelta(days=1)
    net.to_parquet(tmp_path / "trial_gross_equities.parquet")
    with pytest.raises(ValueError, match="does not match"):
        AUDIT.audit_return_panel(tmp_path / "trial_net_equities.parquet", draws=20, blocks=4)


def test_replay_requires_both_artifact_types(tmp_path):
    with pytest.raises(ValueError, match="requires saved"):
        AUDIT.run_audit(tmp_path, tmp_path, draws=20, blocks=4)
