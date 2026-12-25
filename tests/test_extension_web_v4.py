"""Cross-runtime MineAI operating-cost and corrected lagged-recurrence parity."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.mine.diagnostics import operating_cost_scenario
from quantai.mine.simulator import simulate_miner

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/web/src"


def test_browser_operating_cost_and_lagged_backend_parity():
    if not shutil.which("node") or not (ROOT / "apps/web/node_modules/typescript").exists():
        pytest.skip("Node/TypeScript dependency not installed")
    result = subprocess.run(
        ["node", str(ROOT / "apps/web/tests/extension-web-v4.cjs"), "--parity"],
        capture_output=True, check=True, text=True, timeout=30,
    )
    witness = json.loads(result.stdout)
    for row in witness["scenarios"]:
        s = row["input"]
        expected = operating_cost_scenario(
            s["priceUsdPerBtc"], s["difficultyTrillions"] * 1e12, s["tariffUsdKwh"], s["rigId"],
            uptime=s["uptime"], auxiliary_power_fraction=s["auxiliaryPowerFraction"],
            fixed_cost_usd_day=s["fixedCostUsdDay"], subsidy=s["subsidyBtc"],
            fee_share=s["feeShare"], pool_fee=s["poolFee"],
        )
        for key in ("revenue_usd_day", "kwh_day", "power_cost_usd_day", "fixed_cost_usd_day",
                    "margin_usd_day", "breakeven_tariff_usd_kwh"):
            assert row["result"][key] == (
                None if expected[key] is None else pytest.approx(expected[key], abs=1e-10)
            )
    d = witness["determinism"]
    o = d["opts"]
    sim = simulate_miner(
        price=d["price"], difficulty=d["difficulty"], tariff=d["tariff"], rig=d["rig"],
        n_paths=o["nPaths"], horizon_months=o["horizonMonths"], seed=o["seed"],
        volatility=o["volatility"], drift=o["drift"], diff_trend=o["diffTrend"],
        diff_price_beta=o["diffPriceBeta"], diff_shock_vol=o["diffShockVol"],
        initial_price_log_return=o["initialPriceLogReturn"], halving_month=o["halvingMonth"],
        halving_diff_drop=o["halvingDiffDrop"],
    )
    actual = witness["deterministic"]
    for quantile in ("p10", "p50", "p90"):
        assert actual[quantile] == pytest.approx(sim["quantiles"][quantile], abs=1e-10)
    assert actual["lossProbability"] == sim["loss_probability"]
    assert actual["probAnyMonthLoss"] == sim["prob_any_month_loss"]


def test_mine_controls_and_stale_export():
    source = (SRC / "components/MineScenarioComparison.tsx").read_text(encoding="utf-8")
    assert "ScenarioFields name=\"Scenario A\"" in source
    assert "ScenarioFields name=\"Scenario B\"" in source
    assert "parseDraft(a)" in source and "parseDraft(b)" in source
    assert "disabled={stale}" in source
    assert "last applied scenarios" in source


def test_cost_ledger_and_sensitivity_are_accessible():
    source = (SRC / "components/MineScenarioComparison.tsx").read_text(encoding="utf-8")
    assert "operating component ledger" in source
    assert "signed B minus A margin bridge" in source
    assert "tariff sensitivity (USD/kWh, USD/day)" in source
    assert 'label="Conditional operating margin A and B' in source
    assert "Undefined:" in source
    assert "not a forecast" in source or "not stored snapshots or market probabilities" in source
    assert "No prices, quotes or forecasts are fetched" in source


def test_common_seed_and_historical_distinction():
    source = (SRC / "components/MineScenarioComparison.tsx").read_text(encoding="utf-8")
    assert "same browser pseudo-random draws" in source
    assert "Browser PRNG differs from Python/NumPy" in source
    assert "not the median of paired differences" in source
    assert "remain historical evidence" in source
    assert "URL.createObjectURL" in source and "URL.revokeObjectURL" in source
    assert "<MineScenarioComparison/>" in (SRC / "app/mine/page.tsx").read_text(encoding="utf-8")
