"""Cost model and performance metrics: closed-form / hand-computed checks."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest import metrics
from quantai.backtest.costs import CostModel


def test_linear_cost_hand_computed():
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.0)
    dw = pd.DataFrame([[0.5, -0.5], [0.0, 1.0]], index=pd.bdate_range("2022-01-03", periods=2), columns=["A", "B"])
    cost = cm.cost_series(dw)
    assert cost.iloc[0] == pytest.approx(1.0 * 3.0 / 1e4)
    assert cost.iloc[1] == pytest.approx(1.0 * 3.0 / 1e4)


def test_impact_cost_hand_computed():
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.1, capital=1e9)
    dw = np.array([0.5, 0.0])
    sigma = np.array([0.02, 0.02])
    adv = np.array([1e9, 1e9])
    expected = 0.5 * (3e-4 + 0.1 * 0.02 * np.sqrt(0.5))
    assert cm.cost_for_trade(dw, sigma, adv) == pytest.approx(expected, rel=1e-12)


def test_cost_model_presets():
    assert CostModel.zero().linear_bps == 0.0
    cm5 = CostModel.from_bps(5.0)
    assert cm5.linear_bps == pytest.approx(5.0)
    assert cm5.impact_kappa > 0
    assert CostModel.from_bps(20.0).linear_bps >= CostModel.from_bps(5.0).linear_bps


def test_cost_is_linear_in_trade_size_without_impact():
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.0)
    assert cm.cost_for_trade(np.array([0.25])) == pytest.approx(cm.cost_for_trade(np.array([0.5])) / 2.0)
    assert cm.cost_for_trade(np.array([-0.5])) == pytest.approx(cm.cost_for_trade(np.array([0.5])))


def test_sharpe_and_volatility_hand_computed():
    r = pd.Series([0.01, -0.01, 0.01, -0.01] * 25)
    assert metrics.sharpe(r, periods_per_year=252) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))
    assert metrics.annual_volatility(r, periods_per_year=252) == pytest.approx(r.std(ddof=1) * np.sqrt(252))
    const = pd.Series([0.001] * 50)
    assert metrics.sharpe(const) == 0.0


def test_max_drawdown_hand_computed():
    r = pd.Series([0.10, -0.20, 0.05])
    # equity: 1.10, 0.88, 0.924 -> peak 1.10 -> dd 0.88/1.10 - 1 = -0.20
    assert metrics.max_drawdown(r) == pytest.approx(0.20)
    assert metrics.max_drawdown(pd.Series([0.01, 0.02, 0.03])) == pytest.approx(0.0)
    assert metrics.drawdown_series(r).min() == pytest.approx(-0.20)


def test_cagr_hand_computed():
    r = pd.Series([0.01] * 252)
    assert metrics.cagr(r, periods_per_year=252) == pytest.approx(1.01**252 - 1.0)


def test_var_and_cvar_hand_computed():
    r = pd.Series([-0.05, -0.04, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 0.04] * 30)
    # 5% quantile of the 10-value pattern is the smallest values: -0.05, -0.04, -0.03 ...
    var95 = metrics.var_historical(r, 0.95)
    cvar95 = metrics.cvar_historical(r, 0.95)
    assert var95 == pytest.approx(0.05, abs=1e-9)
    assert cvar95 == pytest.approx(0.05, abs=1e-9)  # tail is all -0.05 at the 5% cut
    var90 = metrics.var_historical(r, 0.90)
    cvar90 = metrics.cvar_historical(r, 0.90)
    assert var90 == pytest.approx(0.041, abs=1e-9)
    assert cvar90 >= var90
    assert metrics.cvar_historical(pd.Series([0.01, 0.02, 0.03, 0.04]), 0.95) == pytest.approx(0.0)


def test_turnover_hand_computed():
    idx = pd.bdate_range("2022-01-03", periods=2)
    w = pd.DataFrame([[0.5, 0.5], [1.0, 0.0]], index=idx, columns=["A", "B"])
    # rebalance rows only (both rows non-NaN): turnover = 0.5+0.5 = 1.0 on each row
    assert metrics.turnover(w) == pytest.approx(1.0)
