"""Extension M07–M12: regression witnesses for execution and research evidence."""

from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest import metrics
from quantai.backtest.costs import CostModel
from quantai.backtest.engine import equal_weight_weights, run_backtest
from quantai.backtest.ladder import (
    FACTORS,
    LadderCell,
    ladder_loss_decomposition,
    shapley_values,
    verdict_gate,
)


@pytest.fixture
def panel():
    idx = pd.bdate_range("2022-01-03", periods=5)
    r = pd.DataFrame(0.0, index=idx, columns=["A", "B"])
    w = pd.DataFrame(np.nan, index=idx, columns=r.columns)
    w.iloc[0] = [0.5, 0.5]
    return w, r


def test_m07_missing_axes_and_duplicate_dates_fail_closed(panel):
    w, r = panel
    with pytest.raises(ValueError, match="missing trading"):
        run_backtest(w, r.iloc[:-1])
    with pytest.raises(ValueError, match="missing trading"):
        run_backtest(w, r[["A"]])
    dup = pd.concat([r.iloc[:1], r])
    with pytest.raises(ValueError, match="unique"):
        run_backtest(w, dup)
    with pytest.raises(ValueError, match="ordered"):
        run_backtest(w.iloc[::-1], r)


def test_m07_realign_by_asset_identity_and_reject_bad_numerics(panel):
    w, r = panel
    r.iloc[1, 0] = 0.1
    pd.testing.assert_series_equal(run_backtest(w, r).net_returns, run_backtest(w, r[["B", "A"]]).net_returns)
    for name, value in [("weight", np.inf), ("return", np.inf), ("return", -1.01)]:
        ww, rr = w.copy(), r.copy()
        (ww if name == "weight" else rr).iloc[1, 0] = value
        with pytest.raises(ValueError):
            run_backtest(ww, rr)
    with pytest.raises(ValueError):
        run_backtest(w, r, periods_per_year=0)
    with pytest.raises(ValueError, match="benchmark"):
        run_backtest(w, r, benchmark_returns=r["A"].iloc[:-1])
    with pytest.raises(ValueError, match="evaluation"):
        run_backtest(w, r, eval_start="2025-01-01")


def test_m08_legacy_missing_return_is_visible_and_strict_mode_fails_held(panel):
    w, r = panel
    r.iloc[2, 0] = np.nan
    legacy = run_backtest(w, r)
    assert legacy.metrics["missing_held_asset_observations"] == 1
    assert legacy.metrics["missing_returns_policy"] == "zero"
    with pytest.raises(ValueError, match="missing return for held asset"):
        run_backtest(w, r, missing_returns="raise_held")
    cash = w.copy()
    cash.iloc[0] = [0.0, 1.0]
    strict = run_backtest(cash, r, missing_returns="raise_held")
    assert strict.metrics["missing_held_asset_observations"] == 0


@pytest.mark.parametrize("kwargs", [{"fee_bps": -1}, {"capital": 0}, {"half_spread_bps": np.inf}, {"impact_kappa": np.nan}])
def test_m09_cost_parameters_must_be_admissible(kwargs):
    with pytest.raises(ValueError, match="cost parameters"):
        CostModel(**kwargs)


def test_m09_cost_matrix_is_label_safe_and_matches_trade_path(panel):
    w, _ = panel
    dw = w.fillna(0.0)
    sigma = pd.DataFrame(0.02, index=dw.index, columns=dw.columns)
    adv = pd.DataFrame(1e9, index=dw.index, columns=dw.columns)
    m = CostModel(require_impact_inputs=True)
    with pytest.raises(ValueError, match="labels"):
        m.cost_series(dw, sigma[["B", "A"]], adv)
    vector_cost = m.cost_series(dw, sigma, adv)
    scalar_cost = [m.cost_for_trade(a, s, v) for a, s, v in zip(dw.to_numpy(), sigma.to_numpy(), adv.to_numpy(), strict=True)]
    assert np.allclose(vector_cost.to_numpy(), scalar_cost)
    sigma.iloc[0, 0] = np.nan
    with pytest.raises(ValueError, match="invalid impact"):
        m.cost_series(dw, sigma, adv)
    with pytest.raises(ValueError, match="required"):
        m.cost_for_trade(np.array([0.1, 0.2]))


def test_m10_insolvency_is_not_followed_by_fictional_wealth(panel):
    w, r = panel
    r.iloc[1] = [-1.0, -1.0]
    with pytest.raises(ValueError, match="insolvent"):
        run_backtest(w, r)
    w, r = panel
    r.iloc[1] = [0.0, 0.0]
    w.iloc[0] = [1.0, 0.0]
    with pytest.raises(ValueError, match="insolvent"):
        run_backtest(w, r, CostModel(fee_bps=10000, half_spread_bps=0, impact_kappa=0))


def test_m10_drawdown_includes_initial_capital_and_constant_moments_are_finite():
    returns = pd.Series([-0.1, 0.05, 0.02])
    assert metrics.max_drawdown(returns) == pytest.approx(0.1)
    assert metrics.drawdown_series(returns).iloc[0] == pytest.approx(-0.1)
    result = metrics.summarize(pd.Series([0.0] * 8))
    assert result["skew"] == 0.0 and result["kurtosis"] == 3.0


def test_m11_holds_and_empty_universe_do_not_create_phantom_trades():
    weights = pd.DataFrame([[0.5, 0.5], [np.nan, np.nan], [0.6, 0.4], [0.0, 0.0]])
    assert metrics.turnover(weights) == pytest.approx(2.2 / 3)
    idx = pd.bdate_range("2022-01-31", periods=5)
    active = pd.DataFrame(True, index=idx, columns=["A", "B"])
    active.iloc[1:] = False
    targets = equal_weight_weights(active)
    assert targets.iloc[1].tolist() == [0.0, 0.0]
    r = pd.DataFrame(0.0, index=idx, columns=active.columns)
    r.iloc[2:] = 0.1
    out = run_backtest(targets, r)
    assert out.gross_returns.iloc[2:].abs().sum() == 0.0


def test_m12_factorial_evidence_cannot_silently_drop_or_duplicate_cells():
    values = {frozenset(s): float(len(s)) for n in range(4) for s in combinations(FACTORS, n)}
    values.pop(frozenset({"costs"}))
    with pytest.raises(ValueError, match="complete finite"):
        shapley_values(values)
    values[frozenset({"costs"})] = np.inf
    with pytest.raises(ValueError, match="complete finite"):
        shapley_values(values)
    cells = [LadderCell(False, False, False, 1.0)] * 2
    with pytest.raises(ValueError, match="duplicate"):
        ladder_loss_decomposition(cells)
    assert verdict_gate(True, True, np.inf)["passed"] is False
    assert verdict_gate(True, True, np.nan)["passed"] is False
