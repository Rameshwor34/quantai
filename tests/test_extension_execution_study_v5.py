"""Synthetic execution integration witnesses (no real market observations)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.execution import ExecutionPolicy, simulate_execution
from quantai.backtest.execution_study import (
    LOOKBACK,
    PANEL_SHA256,
    aggregate_execution,
    aligned_attribution,
    build_inputs,
    load_pinned_panel,
    run_execution_study,
    verify_study_receipt,
)

PANELS = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"


@pytest.fixture(scope="module")
def receipt():
    return run_execution_study(PANELS)


def test_m167_canonical_digests_and_tamper(tmp_path):
    for panel in PANEL_SHA256:
        frame, ppy = load_pinned_panel(PANELS, panel)
        assert len(frame) == 1008
        assert ppy in (252, 365)
    (tmp_path / "multi_asset.json").write_bytes((PANELS / "multi_asset.json").read_bytes()+b" ")
    with pytest.raises(ValueError, match="digest mismatch"):
        load_pinned_panel(tmp_path, "multi_asset")
    with pytest.raises(ValueError, match="unknown"):
        load_pinned_panel(PANELS, "../multi_asset")


def test_m168_prefix_invariance_and_next_bar_execution():
    returns, _ = load_pinned_panel(PANELS, "multi_asset")
    original = build_inputs(returns, "inverse_volatility")
    changed = returns.copy()
    changed.iloc[80:] *= 10
    altered = build_inputs(changed, "inverse_volatility")
    for before, after in zip(original, altered, strict=True):
        pd.testing.assert_frame_equal(before.iloc[:80], after.iloc[:80])
    prefix = build_inputs(returns.iloc[:80], "inverse_volatility")
    for before, after in zip(original, prefix, strict=True):
        pd.testing.assert_frame_equal(before.iloc[:80], after)
    targets, adv, sigma, eligible = original
    result = simulate_execution(targets.iloc[:45], returns.iloc[:45], adv.iloc[:45], sigma.iloc[:45], eligible.iloc[:45])
    assert result.filled_dollars.iloc[:LOOKBACK].abs().sum().sum() == 0
    assert result.filled_dollars.iloc[LOOKBACK].abs().sum() > 0


def test_m169_preselected_full_matrix(receipt):
    assert len(receipt["runs"]) == 18
    assert len(receipt["comparisons"]) == 21
    assert {r["strategy"] for r in receipt["runs"]} == {"equal_weight", "inverse_volatility"}
    assert {r["participation_limit"] for r in receipt["runs"]} == {.02, .1, .25}
    assert receipt["assumptions"]["hypothetical_adv_dollars_per_asset_per_bar"] == 1e6


def test_m170_constraint_accounting_and_stale_explicit(receipt):
    for run in receipt["runs"]:
        s = run["summary"]
        assert s["reconciliation"]["passes"] and s["stale_positions"] == 0
        assert 0 <= s["participation_cap_hit_rate"] <= 1
        assert 0 <= s["cash_budget_hit_rate"] <= 1
        assert s["requested_notional"] == pytest.approx(s["filled_notional"]+s["unfilled_notional"])
        assert abs(s["net_pnl_identity_error"]) < 1e-6
    r, _ = load_pinned_panel(PANELS, "crypto_majors")
    r = r.iloc[:43].copy()
    t, a, s, e = build_inputs(r, "equal_weight")
    r.iloc[21, 0] = np.nan
    p = ExecutionPolicy(missing_mark="stale")
    result = simulate_execution(t, r, a, s, e, p)
    summary = aggregate_execution(result, a, p)
    assert summary["stale_positions"] == 1
    assert summary["stale_mark_value_bar_sum"] > 0


def test_m171_aligned_attribution(receipt):
    for row in receipt["comparisons"]:
        assert row["nav_delta"] == pytest.approx(row["market_pnl_delta"]-row["cost_delta"], abs=1e-6)
    r, _ = load_pinned_panel(PANELS, "crypto_majors")
    r = r.iloc[:43]
    t, a, s, e = build_inputs(r, "equal_weight")
    first = simulate_execution(t, r, a, s, e)
    second = simulate_execution(t.iloc[:-1], r.iloc[:-1], a.iloc[:-1], s.iloc[:-1], e.iloc[:-1])
    with pytest.raises(ValueError, match="identical calendar"):
        aligned_attribution(first, second)


def test_m172_reproducibility_and_aggregate_only(receipt):
    assert receipt == run_execution_study(PANELS)
    assert verify_study_receipt(receipt)
    assert not verify_study_receipt({**receipt, "evidence": "changed"})
    assert receipt["evidence"] == "synthetic_returns_hypothetical_liquidity_not_market_evidence"
    for run in receipt["runs"]:
        assert set(run) == {"panel", "panel_sha256", "strategy", "participation_limit", "periods_per_year", "summary"}
        assert "ledger" not in run
