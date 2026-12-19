"""Property-based tests (Hypothesis) for the core maths: costs, splitters, DSR, HRP, metrics, miner.

Each property is an invariant the guide's maths implies, checked on many generated inputs
instead of one hand-picked case. Fixed example counts and no deadline keep CI deterministic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from quantai.backtest.costs import CostModel
from quantai.backtest.metrics import cvar_historical, max_drawdown, var_historical
from quantai.mine.simulator import miner_margin
from quantai.portfolio.hrp import hrp_weights
from quantai.validate.dsr import deflated_sharpe_ratio, expected_max_sharpe
from quantai.validate.purge import PurgedWalkForward

SETTINGS = settings(max_examples=60, deadline=None)

bps = st.floats(min_value=0.0, max_value=200.0, allow_nan=False)
seeds = st.integers(min_value=0, max_value=2**31 - 1)


def _trades(seed: int, t: int = 40, n: int = 5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dw = rng.normal(0.0, 0.05, size=(t, n)) * (rng.random((t, n)) < 0.6)
    return pd.DataFrame(dw, index=pd.bdate_range("2022-01-03", periods=t))


# ----------------------------------------------------------------- costs


@SETTINGS
@given(seed=seeds, fee=bps, spread=bps, kappa=st.floats(0.0, 1.0))
def test_costs_are_non_negative(seed: int, fee: float, spread: float, kappa: float) -> None:
    dw = _trades(seed)
    sigma = np.full(dw.shape, 0.02)
    adv = np.full(dw.shape, 5e8)
    c = CostModel(fee, spread, kappa).cost_series(dw, sigma, adv)
    assert (c >= 0).all()


@SETTINGS
@given(seed=seeds, low=bps, extra=st.floats(0.0, 100.0), kappa=st.floats(0.0, 1.0))
def test_costs_monotone_in_fee(seed: int, low: float, extra: float, kappa: float) -> None:
    """Higher fees never lower the cost of the same trades (so never raise net return)."""
    dw = _trades(seed)
    sigma = np.full(dw.shape, 0.02)
    adv = np.full(dw.shape, 5e8)
    a = CostModel(low, 2.0, kappa).cost_series(dw, sigma, adv)
    b = CostModel(low + extra, 2.0, kappa).cost_series(dw, sigma, adv)
    assert (b.to_numpy() >= a.to_numpy() - 1e-15).all()


@SETTINGS
@given(seed=seeds, fee=bps, spread=bps, scale=st.floats(0.0, 10.0))
def test_linear_costs_scale_with_trade_size(seed: int, fee: float, spread: float, scale: float) -> None:
    dw = _trades(seed)
    m = CostModel(fee, spread, 0.0)
    assert np.allclose(m.cost_series(dw * scale).to_numpy(), scale * m.cost_series(dw).to_numpy())


@SETTINGS
@given(fee=bps, spread=bps, kappa=st.floats(0.0, 1.0))
def test_no_trade_no_cost(fee: float, spread: float, kappa: float) -> None:
    dw = pd.DataFrame(np.zeros((10, 4)))
    assert CostModel(fee, spread, kappa).cost_series(dw, np.full((10, 4), 0.02), np.full((10, 4), 1e8)).sum() == 0


# ----------------------------------------------------------------- purged walk-forward


@SETTINGS
@given(
    n=st.integers(60, 3000),
    folds=st.integers(1, 8),
    horizon=st.integers(0, 20),
    embargo=st.floats(0.0, 0.05),
)
def test_purged_walk_forward_invariants(n: int, folds: int, horizon: int, embargo: float) -> None:
    splitter = PurgedWalkForward(n_folds=folds, embargo_frac=embargo, label_horizon=horizon)
    try:
        out = splitter.split(n)
    except ValueError:
        assume(False)
        return
    assert out, "at least one fold"
    prev_end = None
    for f in out:
        a, b = int(f.test.min()), int(f.test.max()) + 1
        assert np.array_equal(f.test, np.arange(a, b)), "test block is contiguous"
        if prev_end is not None:
            assert a >= prev_end, "test blocks do not overlap and move forward"
        prev_end = b
        assert not np.intersect1d(f.train, f.test).size
        # no train label window [t, t+h] reaches the test block
        assert (f.train + horizon < a).all()
        # embargoed and purged samples never train
        assert not np.intersect1d(f.train, f.embargoed).size
        assert not np.intersect1d(f.train, f.purged).size
    assert prev_end == n, "the last test block reaches the end of the sample"


# ----------------------------------------------------------------- deflated Sharpe


@SETTINGS
@given(sr_std=st.floats(1e-4, 1.0), n=st.integers(2, 5000))
def test_expected_max_sharpe_grows_with_trials(sr_std: float, n: int) -> None:
    assert expected_max_sharpe(sr_std, n + 1) >= expected_max_sharpe(sr_std, n) - 1e-12
    assert expected_max_sharpe(sr_std, n) > 0


@SETTINGS
@given(seed=seeds, n=st.integers(1, 2000), more=st.integers(1, 2000))
def test_dsr_never_rises_with_more_trials(seed: int, n: int, more: int) -> None:
    """Counting more configurations can only make the deflated Sharpe stricter."""
    r = np.random.default_rng(seed).normal(0.0005, 0.01, 500)
    a = deflated_sharpe_ratio(r, n_trials=n, sr_std=0.05).dsr
    b = deflated_sharpe_ratio(r, n_trials=n + more, sr_std=0.05).dsr
    assert 0.0 <= b <= 1.0
    assert b <= a + 1e-12


# ----------------------------------------------------------------- HRP


@settings(max_examples=30, deadline=None)
@given(seed=seeds, k=st.integers(2, 9), scale=st.floats(0.01, 100.0))
def test_hrp_weights_valid_and_scale_invariant(seed: int, k: int, scale: float) -> None:
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.01, 300)
    r = pd.DataFrame({f"A{i}": (0.2 + 0.1 * i) * f + rng.normal(0, 0.005 + 0.002 * i, 300) for i in range(k)})
    w = hrp_weights(r)
    assert (w > 0).all()
    assert w.sum() == pytest.approx(1.0)
    pd.testing.assert_series_equal(w, hrp_weights(r * scale), check_exact=False, rtol=1e-8)


# ----------------------------------------------------------------- metrics


@SETTINGS
@given(seed=seeds, alpha=st.floats(0.8, 0.99))
def test_drawdown_bounded_and_cvar_beyond_var(seed: int, alpha: float) -> None:
    r = np.random.default_rng(seed).normal(0.0, 0.02, 400)
    dd = max_drawdown(r)
    assert 0.0 <= dd <= 1.0
    assert cvar_historical(r, alpha) >= var_historical(r, alpha) - 1e-12


# ----------------------------------------------------------------- miner


@SETTINGS
@given(
    price=st.floats(5_000, 300_000),
    difficulty=st.floats(1e13, 5e14),
    tariff=st.floats(0.0, 0.3),
    extra=st.floats(0.001, 0.2),
    rig=st.sampled_from(["s19j_pro", "s21_pro", "s21_xp"]),
)
def test_miner_margin_monotone_and_breakeven_exact(
    price: float, difficulty: float, tariff: float, extra: float, rig: str
) -> None:
    base = miner_margin(price, difficulty, tariff, rig)
    assert miner_margin(price, difficulty, tariff + extra, rig)["margin_usd_day"] < base["margin_usd_day"]
    assert miner_margin(price * 1.1, difficulty, tariff, rig)["margin_usd_day"] > base["margin_usd_day"]
    assert miner_margin(price, difficulty * 1.1, tariff, rig)["margin_usd_day"] < base["margin_usd_day"]
    at_be = miner_margin(price, difficulty, base["breakeven_tariff"], rig)
    assert at_be["margin_usd_day"] == pytest.approx(0.0, abs=1e-9 * max(1.0, at_be["revenue_usd_day"]))
