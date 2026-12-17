"""Leakage test 4/6 — One-bar delay.

A signal decided at time t can trade no earlier than the next bar (t+1): it must not
earn the return of bar t, and the trade cost is paid when the position is applied.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import run_backtest


def _toy_frame():
    dates = pd.bdate_range("2022-01-03", periods=5)
    cols = ["A", "B"]
    returns = pd.DataFrame(
        [
            [0.00, 0.0],
            [0.10, 0.0],
            [0.00, 0.0],
            [0.00, 0.0],
            [0.00, 0.0],
        ],
        index=dates,
        columns=cols,
    )
    weights = pd.DataFrame(np.nan, index=dates, columns=cols)
    weights.iloc[0] = [0.5, 0.5]  # decided on day 0 with information up to day 0
    return dates, returns, weights


def test_signal_does_not_earn_the_decision_bar_return():
    dates, returns, weights = _toy_frame()
    res = run_backtest(weights, returns, CostModel.zero())
    # Day 0: no position yet (weight decided at the close of day 0 is applied at day 1).
    assert res.gross_returns.iloc[0] == pytest.approx(0.0)
    # Day 1: the +10% return of asset A is earned on 50% weight.
    assert res.gross_returns.iloc[1] == pytest.approx(0.05)
    # Later bars: asset A has zero return, B is zero -> nothing.
    assert res.gross_returns.iloc[2] == pytest.approx(0.0)
    assert res.net_returns.iloc[2] == pytest.approx(0.0)


def test_signal_equal_to_todays_return_cannot_earn_today():
    """A 'perfect' signal that holds each day's best asset is only invested from the next bar.

    Returns are built so that each day's best asset has zero return on the following day;
    the same-day oracle (sum of daily best returns) is 0.15, while the delayed strategy earns 0.
    """
    dates = pd.bdate_range("2022-01-03", periods=6)
    cols = ["A", "B", "C"]
    returns = pd.DataFrame(
        [
            [0.01, 0.00, -0.01],   # best A
            [0.00, 0.05, 0.00],    # best B (A is flat)
            [0.02, 0.00, 0.00],    # best A (B is flat)
            [0.00, 0.00, 0.03],    # best C (A is flat)
            [0.00, 0.04, 0.00],    # best B (C is flat)
            [0.01, 0.00, 0.00],    # best A (B is flat)
        ],
        index=dates,
        columns=cols,
    )
    # Oracle weights: on each day hold 100% of that day's best asset (known only in hindsight).
    oracle = pd.DataFrame(0.0, index=dates, columns=cols)
    for d in dates:
        best = returns.loc[d].idxmax()
        oracle.loc[d, best] = 1.0
    res = run_backtest(oracle, returns, CostModel.zero())
    same_day_oracle = float(returns.max(axis=1).sum())
    assert same_day_oracle == pytest.approx(0.16)
    # The engine applies weights one bar later: day t holds best(t-1), which returns 0 here.
    assert res.gross_returns.iloc[0] == pytest.approx(0.0)
    assert float(res.gross_returns.sum()) == pytest.approx(0.0)
    assert float(res.gross_returns.sum()) < same_day_oracle


def test_cost_is_paid_when_the_position_is_applied_not_when_decided():
    dates, returns, weights = _toy_frame()
    cm = CostModel(fee_bps=1.0, half_spread_bps=2.0, impact_kappa=0.0, capital=1e9)
    res = run_backtest(weights, returns, cm)
    assert res.costs.iloc[0] == pytest.approx(0.0)
    assert res.costs.iloc[1] == pytest.approx(1.0 * 3.0 / 1e4)  # turnover 1.0 x 3 bps
    assert res.turnover.iloc[1] == pytest.approx(1.0)
    assert res.turnover.iloc[2] == pytest.approx(0.0)  # hold row -> no trade
    assert res.net_returns.iloc[1] == pytest.approx(0.05 - 3e-4)


def test_hold_rows_do_not_trade_or_earn_on_decision_bar(panel):
    close, _ = panel
    rets = close.pct_change(fill_method=None).iloc[1:]
    idx = rets.index
    cols = list(rets.columns)
    w = pd.DataFrame(np.nan, index=idx, columns=cols)
    w.iloc[5] = 1.0 / len(cols)
    res = run_backtest(w, rets.fillna(0.0), CostModel.zero())
    assert res.gross_returns.iloc[:6].abs().sum() == pytest.approx(0.0)
    first_active = int(np.argmax(np.abs(res.gross_returns.to_numpy()) > 0))
    assert first_active == 6
