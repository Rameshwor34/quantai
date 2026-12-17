"""Shared fixtures for the QuantAI test-suite (synthetic data only)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_panel(
    n_days: int = 520,
    n_assets: int = 10,
    seed: int = 7,
    mu: float = 0.0003,
    sigma: float = 0.012,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Random-walk price/volume panel (dates x tickers). Deterministic for a given seed."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-02", periods=n_days)
    cols = [f"A{i:02d}" for i in range(n_assets)]
    rets = rng.normal(mu, sigma, size=(n_days, n_assets))
    close = pd.DataFrame(100.0 * np.exp(np.cumsum(rets, axis=0)), index=dates, columns=cols)
    volume = pd.DataFrame(rng.lognormal(12.0, 0.4, size=(n_days, n_assets)), index=dates, columns=cols)
    return close, volume


@pytest.fixture
def panel() -> tuple[pd.DataFrame, pd.DataFrame]:
    return make_panel()


@pytest.fixture
def small_panel() -> tuple[pd.DataFrame, pd.DataFrame]:
    return make_panel(n_days=320, n_assets=8, seed=11)
