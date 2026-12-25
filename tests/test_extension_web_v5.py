"""Execution workbench Python-TypeScript parity and presentation contracts."""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from quantai.backtest.execution import ExecutionPolicy, reconcile_execution, simulate_execution

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/web/src"


def test_browser_execution_matches_python_ledger():
    if not shutil.which("node") or not (ROOT / "apps/web/node_modules/typescript").exists():
        pytest.skip("Node/TypeScript dependency not installed")
    proc = subprocess.run(
        ["node", str(ROOT / "apps/web/tests/extension-web-v5.cjs"), "--parity"],
        capture_output=True, check=True, text=True, timeout=30,
    )
    for witness in json.loads(proc.stdout):
        inputs = witness["input"]
        policy = ExecutionPolicy(**witness["policy"])
        dates = pd.to_datetime(inputs["dates"])
        assets = inputs["assets"]

        frames = {
            name: pd.DataFrame(inputs[name], index=dates, columns=assets)
            for name in ("returns", "adv", "sigma", "eligible")
        }
        targets = pd.DataFrame(
            [row if row is not None else [float("nan")] * len(assets) for row in inputs["targets"]],
            index=dates, columns=assets,
        )
        result = simulate_execution(
            targets, frames["returns"], frames["adv"], frames["sigma"], frames["eligible"], policy,
        )
        browser = witness["result"]
        for row, (date, expected) in zip(browser["ledger"], result.ledger.iterrows(), strict=True):
            assert row["date"] == date.strftime("%Y-%m-%d")
            for key in expected.index.difference(["stale_mark_value", "stale_positions"]):
                assert row[key] == pytest.approx(expected[key], abs=1e-7)
        for key in ("requested_dollars", "filled_dollars", "ending_positions"):
            expected = getattr(result, key).to_numpy().tolist()
            for left, right in zip(browser[key], expected, strict=True):
                assert left == pytest.approx(right, abs=1e-7)
        assert reconcile_execution(result)["passes"]


def test_workbench_controls_and_static_data_only():
    s = (SRC / "components/ExecutionCapacityWorkbench.tsx").read_text(encoding="utf-8")
    assert "CAPACITY_FIELDS.map" in s
    assert "fetchVerifiedReturnPanel(selected.id" in s
    assert 'dataUrl(`returns/' in (SRC / "lib/executionRecipe.ts").read_text(encoding="utf-8")
    assert "parseCapacityDraft(draft)" in s
    assert "disabled={!report||stale}" in s
    assert "Unfilled orders expire" in s
    assert "previous-bar targets" in s


def test_capacity_comparison_is_auditable_and_accessible():
    s = (SRC / "components/ExecutionCapacityWorkbench.tsx").read_text(encoding="utf-8")
    assert 'label="Hypothetical cash-funded ending NAV' in s
    assert "side-by-side capacity summary" in s
    assert "execution constraint counts" in s
    assert "maximum absolute accounting residuals" in s
    assert "daily aggregate execution ledger A" in s
    assert "daily aggregate execution ledger B" in s
    assert "not validated capacity estimates" in s
    assert "URL.createObjectURL" in s
    assert "URL.revokeObjectURL" in s
    assert "<ExecutionCapacityWorkbench selected={currentSet}/>" in (SRC / "app/risk/page.tsx").read_text(encoding="utf-8")
