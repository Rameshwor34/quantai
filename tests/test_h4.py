"""H4 test: causal forecasts, the pre-registered rejection rule and the robustness check."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.mine.h4 import _forecasts, h4_test


def _series(beta: float, n: int = 140, drift: float = 0.0, noise: float = 0.01, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    ret = rng.normal(0.0, 0.2, n)
    dlog = np.empty(n)
    dlog[0] = 0.0
    dlog[1:] = drift + beta * ret[:-1] + rng.normal(0, noise, n - 1)
    return pd.DataFrame(
        {"month": pd.date_range("2010-01-01", periods=n, freq="MS"), "difficulty": np.exp(np.cumsum(dlog)), "ret_price": ret}
    )


def test_strong_price_link_is_not_rejected():
    r = h4_test(_series(beta=0.4), data="toy", data_note="toy")
    assert r["error_reduction_significant"] is True
    assert r["rejected"] is False
    assert r["verdict"].startswith("H4 not rejected")


def test_no_price_link_is_rejected():
    r = h4_test(_series(beta=0.0, noise=0.05), data="toy", data_note="toy")
    assert r["rejected"] is True
    assert r["error_reduction_significant"] is False


def test_robustness_check_separates_drift_from_price():
    # Pure drift and no price link: the driftless benchmark is beaten by the intercept alone,
    # the drift-trend robustness check is not.
    r = h4_test(_series(beta=0.0, drift=0.05, noise=0.01), data="toy", data_note="toy")
    assert r["error_reduction_significant"] is True
    assert r["robustness_drift_trend"]["error_reduction_significant"] is False
    assert r["robustness_drift_trend"]["pre_registered"] is False


def test_forecasts_use_only_past_data():
    df = _series(beta=0.3)
    f1 = _forecasts(df)
    tampered = df.copy()
    tampered.loc[tampered.index[-1], "difficulty"] *= 50.0  # change the last month only
    f2 = _forecasts(tampered)
    # Every forecast before the last month is unchanged; only the last actual moves.
    pd.testing.assert_series_equal(f1["forecast_price"].iloc[:-1], f2["forecast_price"].iloc[:-1])
    assert f1["forecast_price"].iloc[-1] == pytest.approx(f2["forecast_price"].iloc[-1])
    assert f1["actual"].iloc[-1] != f2["actual"].iloc[-1]


def test_too_short_series_raises():
    with pytest.raises(ValueError):
        h4_test(_series(beta=0.3, n=30), data="toy", data_note="toy")


@pytest.mark.parametrize("kind", ["duplicate", "gap"])
def test_month_calendar_is_not_silently_reindexed(kind):
    df = _series(beta=0.3)
    if kind == "duplicate":
        df.loc[20, "month"] = df.loc[19, "month"] + pd.Timedelta(days=10)
    else:
        df = df.drop(index=20)
    with pytest.raises(ValueError, match="consecutive calendar month"):
        _forecasts(df)


@pytest.mark.parametrize("value", [0.0, -1.0, np.nan, np.inf])
def test_invalid_difficulty_is_rejected_before_log(value):
    df = _series(beta=0.3)
    df.loc[20, "difficulty"] = value
    with pytest.raises(ValueError, match="positive and finite"):
        _forecasts(df)


def test_only_initial_return_may_be_missing():
    df = _series(beta=0.3)
    df.loc[0, "ret_price"] = np.nan
    assert len(_forecasts(df)) == len(df) - 24
    df.loc[15, "ret_price"] = np.nan
    with pytest.raises(ValueError, match="finite price returns"):
        _forecasts(df)


def test_month_parsing_sorts_by_time_and_retains_causal_order():
    df = _series(beta=0.3)
    expected = _forecasts(df)
    shuffled = df.sample(frac=1.0, random_state=9)
    shuffled["month"] = shuffled["month"].dt.strftime("%Y-%m-%d")
    pd.testing.assert_frame_equal(expected, _forecasts(shuffled))
