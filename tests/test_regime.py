"""Regime-dependence controls: yearly breakdown and look-ahead-free volatility regimes."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quantai.backtest.metrics import sharpe
from quantai.validate.regime import (
    HIGH,
    LOW,
    WARMUP,
    regime_breakdown,
    regime_report,
    trailing_volatility,
    volatility_regimes,
    yearly_breakdown,
)


def _series(n: int = 900, seed: int = 3, start: str = "2019-01-01") -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    return pd.Series(rng.normal(0.0003, 0.01, n), index=idx)


def test_yearly_breakdown_splits_by_calendar_year() -> None:
    s = _series()
    years = yearly_breakdown(s, 252.0)
    assert [y["year"] for y in years] == sorted(set(s.index.year))
    assert sum(y["n_obs"] for y in years) == len(s)
    for y in years:
        chunk = s[s.index.year == y["year"]]
        assert y["sharpe"] == pytest.approx(sharpe(chunk.to_numpy(), 252.0))
        assert y["total_return"] == pytest.approx(float(np.prod(1 + chunk.to_numpy()) - 1))


def test_yearly_breakdown_marks_partial_years() -> None:
    s = _series(n=300, start="2021-10-01")
    years = yearly_breakdown(s, 252.0)
    assert years[0]["partial"] is True  # Oct-Dec only
    assert years[0]["year"] == 2021


def test_trailing_volatility_uses_only_past_bars() -> None:
    s = _series(n=60)
    vol = trailing_volatility(s, window=10)
    # vol at bar t is the std of bars t-10 .. t-1
    t = 30
    expected = s.iloc[t - 10 : t].std(ddof=1)
    assert vol.iloc[t] == pytest.approx(expected)
    assert vol.iloc[:10].isna().all()


def test_volatility_regimes_separate_calm_and_stress() -> None:
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=600)
    sig = np.where((np.arange(600) // 100) % 2 == 0, 0.005, 0.03)  # alternating calm/stress blocks
    m = pd.Series(rng.normal(0, sig), index=idx)
    lab = volatility_regimes(m, window=10)
    stress_blocks = (np.arange(600) // 100) % 2 == 1
    settled = np.zeros(600, dtype=bool)
    for start in range(0, 600, 100):
        settled[start + 15 : start + 100] = True  # skip the window right after each switch
    ready = settled & (lab.to_numpy() != WARMUP)
    labels = lab.to_numpy()
    high_in_stress = (labels[ready & stress_blocks] == HIGH).mean()
    high_in_calm = (labels[ready & ~stress_blocks] == HIGH).mean()
    # The threshold is the median of past trailing vol, so 'high' means 'above typical vol':
    # stress bars are almost all high, and calm bars are high much less often.
    assert high_in_stress > 0.9
    assert high_in_calm < high_in_stress - 0.25
    assert 0.3 < (labels[lab.to_numpy() != WARMUP] == HIGH).mean() < 0.7


def test_regime_breakdown_counts_and_gap() -> None:
    s = _series(n=400)
    m = _series(n=400, seed=9)
    lab = volatility_regimes(m, window=21)
    out = regime_breakdown(s, lab, 252.0)
    assert out[HIGH]["n_obs"] + out[LOW]["n_obs"] + out["warmup_obs"] == len(s)
    assert out["sharpe_gap_high_minus_low"] == pytest.approx(out[HIGH]["sharpe"] - out[LOW]["sharpe"])
    assert 0.0 <= out["share_high"] <= 1.0


def test_regime_report_shape() -> None:
    s = _series()
    rep = regime_report(s, _series(seed=5), 252.0, window=21)
    assert {"overall", "years", "volatility", "share_years_positive", "worst_year", "best_year"} <= rep.keys()
    assert rep["overall"]["n_obs"] == len(s)
    assert 0.0 <= rep["share_years_positive"] <= 1.0


def test_bad_window_rejected() -> None:
    with pytest.raises(ValueError):
        trailing_volatility(_series(n=20), window=1)


@settings(max_examples=40, deadline=None)
@given(
    seed=st.integers(0, 10_000),
    cut=st.integers(80, 299),
    window=st.integers(2, 30),
)
def test_regime_labels_are_truncation_invariant(seed: int, cut: int, window: int) -> None:
    """Deleting every bar after ``cut`` never changes a label at or before ``cut`` (no look-ahead)."""
    m = _series(n=300, seed=seed)
    full = volatility_regimes(m, window=window)
    trunc = volatility_regimes(m.iloc[: cut + 1], window=window)
    pd.testing.assert_series_equal(full.iloc[: cut + 1], trunc, check_names=False)


@settings(max_examples=40, deadline=None)
@given(seed=st.integers(0, 10_000), scale=st.floats(0.1, 10.0))
def test_regime_labels_scale_invariant(seed: int, scale: float) -> None:
    """Rescaling market returns by a positive constant leaves the regimes unchanged."""
    m = _series(n=250, seed=seed)
    a = volatility_regimes(m, window=15)
    b = volatility_regimes(m * scale, window=15)
    # equality of trailing vol and its median can flip on round-off; allow a handful of ties
    assert (a != b).sum() <= 2
