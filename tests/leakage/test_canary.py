"""Leakage test 2/6 — Canary.

A planted future column must be caught by the look-ahead detector; causal columns must not.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.backtest.models import FEATURE_COLUMNS, cross_sectional_z, make_long_frame

FLAG_THRESHOLD = 0.90


def _mean_cross_sectional_corr(df: pd.DataFrame, col: str, label_col: str = "label") -> float:
    """Mean over dates of the cross-sectional Pearson correlation between col and label."""
    sub = df[["date", col, label_col]].dropna()
    if sub.empty:
        return 0.0
    vals: list[float] = []
    for _, g in sub.groupby("date"):
        x = g[col].to_numpy(dtype=float)
        y = g[label_col].to_numpy(dtype=float)
        if np.std(x) > 1e-12 and np.std(y) > 1e-12:
            vals.append(float(np.corrcoef(x, y)[0, 1]))
    return float(np.mean(vals)) if vals else 0.0


def _flagged(df: pd.DataFrame, cols: list[str], label_col: str = "label") -> list[str]:
    return [c for c in cols if abs(_mean_cross_sectional_corr(df, c, label_col)) >= FLAG_THRESHOLD]


def test_planted_future_columns_are_caught():
    # Small random-walk panel: 8 assets x 300 days (no skill by construction).
    rng = np.random.default_rng(3)
    dates = pd.bdate_range("2021-01-04", periods=300)
    cols = [f"T{i}" for i in range(8)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (300, 8)), axis=0)), index=dates, columns=cols)
    volume = pd.DataFrame(rng.lognormal(11, 0.3, (300, 8)), index=dates, columns=cols)

    horizon = 5
    long = make_long_frame(close, volume, horizon=horizon)
    # Plant two look-ahead columns: the label itself, and next-bar return (label with horizon 1).
    long["canary_label"] = long["label"]
    nxt = compute_labels_like(close, 1)
    z = cross_sectional_z(nxt).to_numpy(dtype=float).ravel()
    long["canary_next_bar"] = z

    causal_flagged = _flagged(long, FEATURE_COLUMNS)
    assert causal_flagged == [], f"causal features wrongly flagged: {causal_flagged}"

    planted_flagged = _flagged(long, ["canary_label", "canary_next_bar"])
    assert "canary_label" in planted_flagged
    # Next-bar return correlates ~1 with a 1-day label; check with a horizon-1 frame too.
    long1 = make_long_frame(close, volume, horizon=1)
    long1["canary_next_bar"] = z
    assert "canary_next_bar" in _flagged(long1, ["canary_next_bar"])


def test_causal_features_are_not_flagged_on_real_pipeline(panel):
    close, volume = panel
    long = make_long_frame(close, volume, horizon=5)
    assert _flagged(long, FEATURE_COLUMNS) == []


def test_canary_detector_ignores_constant_noise_column():
    rng = np.random.default_rng(5)
    dates = pd.bdate_range("2021-01-04", periods=60)
    df = pd.DataFrame(
        {
            "date": np.repeat(dates.values, 6),
            "label": rng.normal(0, 0.02, 60 * 6),
            "noise": rng.normal(0, 1, 60 * 6),
            "const": 1.0,
        }
    )
    assert _flagged(df, ["noise", "const"]) == []


def compute_labels_like(close: pd.DataFrame, horizon: int) -> pd.DataFrame:
    from quantai.backtest.models import compute_labels

    return compute_labels(close, horizon)
