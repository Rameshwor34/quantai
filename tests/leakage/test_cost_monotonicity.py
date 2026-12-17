"""Leakage test 5/6 — Cost monotonicity.

Higher fees (or higher impact) must never raise net return for the same trades.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import run_backtest


def _random_book(seed: int = 4, n_days: int = 160, n_assets: int = 8):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2021-01-04", periods=n_days)
    cols = [f"S{i}" for i in range(n_assets)]
    returns = pd.DataFrame(rng.normal(0.0005, 0.015, (n_days, n_assets)), index=dates, columns=cols)
    # Rebalance every 10 days: long-short book built from trailing 5-day returns (causal).
    w = pd.DataFrame(np.nan, index=dates, columns=cols)
    mom = returns.rolling(5).sum().shift(1)
    for i in range(10, n_days, 10):
        row = mom.iloc[i - 1].dropna()
        if len(row) < 4:
            continue
        order = row.sort_values()
        k = len(order) // 4
        w.iloc[i - 1, [cols.index(c) for c in order.index[-k:]]] = 1.0 / (2 * k)
        w.iloc[i - 1, [cols.index(c) for c in order.index[:k]]] = -1.0 / (2 * k)
    sigma = returns.rolling(21).std().shift(1).fillna(0.015)
    adv = pd.DataFrame(5e8, index=dates, columns=cols)
    return returns, w, sigma, adv


def test_higher_fees_never_raise_net_returns():
    returns, w, sigma, adv = _random_book()
    nets = {}
    for bps in (0, 5, 10, 20, 50):
        cm = CostModel.from_bps(bps)
        res = run_backtest(w, returns, cm, sigma=sigma, adv=adv)
        nets[bps] = res
    ordered = [0, 5, 10, 20, 50]
    for lo, hi in zip(ordered[:-1], ordered[1:], strict=False):
        a = nets[lo].net_returns.to_numpy()
        b = nets[hi].net_returns.to_numpy()
        assert np.all(b <= a + 1e-12), f"net returns rose from {lo} to {hi} bps"
        assert nets[hi].metrics["total_return"] <= nets[lo].metrics["total_return"] + 1e-12
        assert nets[hi].costs.sum() >= nets[lo].costs.sum() - 1e-12
    # gross return does not depend on the cost model
    g0 = nets[0].gross_returns.to_numpy()
    g50 = nets[50].gross_returns.to_numpy()
    assert np.allclose(g0, g50, rtol=0.0, atol=1e-12)


def test_higher_impact_kappa_never_raises_net_returns():
    returns, w, sigma, adv = _random_book(seed=9)
    low = run_backtest(w, returns, CostModel(fee_bps=1, half_spread_bps=2, impact_kappa=0.05, capital=1e9), sigma=sigma, adv=adv)
    high = run_backtest(w, returns, CostModel(fee_bps=1, half_spread_bps=2, impact_kappa=0.5, capital=1e9), sigma=sigma, adv=adv)
    assert np.all(high.net_returns.to_numpy() <= low.net_returns.to_numpy() + 1e-12)
    assert high.costs.sum() > low.costs.sum()


def test_more_capital_never_lowers_impact_cost():
    returns, w, sigma, adv = _random_book(seed=2)
    small = CostModel(fee_bps=1, half_spread_bps=2, impact_kappa=0.1, capital=1e8)
    big = CostModel(fee_bps=1, half_spread_bps=2, impact_kappa=0.1, capital=1e10)
    r_small = run_backtest(w, returns, small, sigma=sigma, adv=adv)
    r_big = run_backtest(w, returns, big, sigma=sigma, adv=adv)
    assert r_big.costs.sum() >= r_small.costs.sum()
    assert np.all(r_big.net_returns.to_numpy() <= r_small.net_returns.to_numpy() + 1e-12)
