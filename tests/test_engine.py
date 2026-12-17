"""Backtest engine: hand-computed toy portfolio (one-bar delay, drift, costs)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import buy_and_hold_weights, equal_weight_weights, run_backtest


def _toy():
    dates = pd.bdate_range("2022-01-03", periods=5)
    returns = pd.DataFrame(
        [[0.0, 0.0], [0.10, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        index=dates,
        columns=["A", "B"],
    )
    weights = pd.DataFrame(np.nan, index=dates, columns=["A", "B"])
    weights.iloc[0] = [0.5, 0.5]
    return dates, returns, weights


def test_toy_portfolio_zero_cost():
    dates, returns, weights = _toy()
    res = run_backtest(weights, returns, CostModel.zero())
    assert res.gross_returns.iloc[0] == pytest.approx(0.0)
    assert res.gross_returns.iloc[1] == pytest.approx(0.05)
    assert res.gross_returns.iloc[2] == pytest.approx(0.0)
    # weights drift: A = 0.5*1.10/1.05, B = 0.5/1.05
    assert res.weights.iloc[1]["A"] == pytest.approx(0.5 * 1.10 / 1.05)
    assert res.weights.iloc[1]["B"] == pytest.approx(0.5 / 1.05)
    assert res.weights.iloc[1].sum() == pytest.approx(1.0)
    assert res.equity_net.iloc[-1] == pytest.approx(1.05)
    assert res.metrics["total_cost"] == pytest.approx(0.0)


def test_toy_portfolio_linear_cost():
    dates, returns, weights = _toy()
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.0, capital=1e9)
    res = run_backtest(weights, returns, cm)
    assert res.costs.iloc[0] == pytest.approx(0.0)
    assert res.costs.iloc[1] == pytest.approx(3e-4)  # turnover 1.0 x 3 bps
    assert res.net_returns.iloc[1] == pytest.approx(0.05 - 3e-4)
    assert res.gross_returns.iloc[1] == pytest.approx(0.05)
    assert res.metrics["total_cost"] == pytest.approx(3e-4)
    assert res.equity_net.iloc[-1] < res.equity_gross.iloc[-1]


def test_toy_portfolio_impact_cost():
    dates, returns, weights = _toy()
    sigma = pd.DataFrame(0.02, index=dates, columns=["A", "B"])
    adv = pd.DataFrame(1e9, index=dates, columns=["A", "B"])
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.1, capital=1e9)
    res = run_backtest(weights, returns, cm, sigma=sigma, adv=adv)
    # per asset: dw = 0.5, participation = 0.5 * 1e9 / 1e9 = 0.5, impact = 0.1*0.02*sqrt(0.5)
    impact = 0.1 * 0.02 * np.sqrt(0.5)
    expected = 2 * 0.5 * (3e-4 + impact)
    assert res.costs.iloc[1] == pytest.approx(expected, rel=1e-9)


def test_hand_computed_multi_day_rebalance_with_costs():
    dates = pd.bdate_range("2022-01-03", periods=6)
    returns = pd.DataFrame(
        [[0.0, 0.0], [0.10, 0.0], [0.0, 0.10], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        index=dates,
        columns=["A", "B"],
    )
    weights = pd.DataFrame(np.nan, index=dates, columns=["A", "B"])
    weights.iloc[0] = [0.5, 0.5]  # target at day 1: 0.5 / 0.5
    weights.iloc[2] = [1.0, 0.0]  # decided at day 2, applied at day 3
    cm = CostModel(fee_bps=0.0, half_spread_bps=0.0, impact_kappa=0.0)
    res = run_backtest(weights, returns, cm)
    # day 1: +5%, holdings drift to A=0.52381, B=0.47619
    assert res.gross_returns.iloc[1] == pytest.approx(0.05)
    # day 2: B earns 10%: 0.47619 * 0.10 = 0.047619; equity = 1.05 * 1.047619
    assert res.gross_returns.iloc[2] == pytest.approx(0.5 / 1.05 * 0.10)
    eq_after2 = 1.05 * (1 + 0.5 / 1.05 * 0.10)
    assert res.equity_net.iloc[2] == pytest.approx(eq_after2)
    # day 3: target [1, 0] applied: full rebalance happens before the return, which is zero.
    assert res.gross_returns.iloc[3] == pytest.approx(0.0)
    assert res.weights.iloc[3]["A"] == pytest.approx(1.0)
    assert res.weights.iloc[3]["B"] == pytest.approx(0.0)
    # equity is not reset by a rebalance
    assert res.equity_net.iloc[3] == pytest.approx(eq_after2)


def test_buy_and_hold_weights_hold_after_entry():
    dates = pd.bdate_range("2022-01-03", periods=4)
    first = pd.Series({"A": 0.4, "B": 0.6})
    w = buy_and_hold_weights(first, dates)
    assert w.iloc[0].tolist() == [0.4, 0.6]
    assert w.iloc[1:].isna().all().all()


def test_equal_weight_rebalances_monthly_and_sums_to_one():
    dates = pd.bdate_range("2022-01-03", "2022-03-31")
    active = pd.DataFrame(1.0, index=dates, columns=["A", "B", "C"])
    w = equal_weight_weights(active, rebalance="ME")
    rows = w.dropna(how="all")
    assert len(rows) == 3  # Jan, Feb, Mar month-ends
    assert np.allclose(rows.sum(axis=1).to_numpy(), 1.0)
    assert np.allclose(rows.to_numpy(), 1.0 / 3.0)
    # row after a rebalance is a hold row
    first = rows.index[0]
    pos = dates.get_loc(first)
    assert w.iloc[pos + 1].isna().all()
