"""Leakage test 3/6 — Shuffled labels.

When labels are shuffled, an honest pipeline has no skill (out-of-sample information
coefficient about zero). The same detector returns 1.0 for a perfect predictor.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from quantai.backtest.models import FEATURE_COLUMNS, make_long_frame


def _per_date_ic(dates: pd.Series, pred: np.ndarray, y: np.ndarray) -> float:
    df = pd.DataFrame({"date": dates.to_numpy(), "p": pred, "y": y})
    ics: list[float] = []
    for _, g in df.groupby("date"):
        if g["p"].nunique() > 1 and g["y"].nunique() > 1:
            ics.append(float(g["p"].corr(g["y"], method="spearman")))
    return float(np.nanmean(ics)) if ics else 0.0


def test_skill_is_about_zero_with_shuffled_labels(panel):
    close, volume = panel
    long = make_long_frame(close, volume, horizon=5)
    long = long[long[FEATURE_COLUMNS].notna().all(axis=1) & long["label"].notna()].reset_index(drop=True)
    assert len(long) > 500

    rng = np.random.default_rng(42)
    y_shuffled = rng.permutation(long["label"].to_numpy(dtype=float))
    t = long["time_idx"].to_numpy(dtype=int)
    cutoff = int(np.quantile(t, 0.6))
    train = t <= cutoff
    test = t > cutoff

    model = Pipeline([("scale", StandardScaler()), ("ridge", Ridge(alpha=10.0))])
    model.fit(long.loc[train, FEATURE_COLUMNS].to_numpy(dtype=float), y_shuffled[train])
    pred = model.predict(long.loc[test, FEATURE_COLUMNS].to_numpy(dtype=float))

    ic = _per_date_ic(long.loc[test, "date"], pred, y_shuffled[test])
    assert abs(ic) < 0.08, f"shuffled-label IC should be ~0, got {ic:.4f}"

    pearson = float(np.corrcoef(pred, y_shuffled[test])[0, 1])
    assert abs(pearson) < 0.08, f"shuffled-label correlation should be ~0, got {pearson:.4f}"


def test_detector_reports_perfect_skill_for_planted_predictor(panel):
    close, volume = panel
    long = make_long_frame(close, volume, horizon=5)
    long = long[long["label"].notna()].reset_index(drop=True)
    y = long["label"].to_numpy(dtype=float)
    ic = _per_date_ic(long["date"], y, y)
    assert ic == pytest.approx(1.0, abs=1e-9)


def test_chronological_and_shuffled_split_differ_on_a_true_signal():
    """Sanity: when a real signal exists, chronological skill is positive and the shuffled split is near zero."""
    rng = np.random.default_rng(0)
    n_dates, n_assets = 260, 12
    dates = pd.bdate_range("2020-01-02", periods=n_dates)
    x = rng.normal(0, 1, (n_dates, n_assets))
    # Label = signal + noise, crossed in time: past x predicts next label only through persistence.
    y = 0.35 * x + rng.normal(0, 1, (n_dates, n_assets))
    long = pd.DataFrame(
        {
            "date": np.repeat(dates.values, n_assets),
            "t": np.repeat(np.arange(n_dates), n_assets),
            "f1": x.ravel(),
            "label": y.ravel(),
        }
    )
    train = long["t"] < 180
    test = long["t"] >= 180
    from sklearn.linear_model import LinearRegression

    m = LinearRegression().fit(long.loc[train, ["f1"]], long.loc[train, "label"])
    pred = m.predict(long.loc[test, ["f1"]])
    assert _per_date_ic(long.loc[test, "date"], pred, long.loc[test, "label"].to_numpy()) > 0.2

    y_sh = rng.permutation(long["label"].to_numpy())
    m2 = LinearRegression().fit(long.loc[train, ["f1"]], y_sh[train.to_numpy()])
    pred2 = m2.predict(long.loc[test, ["f1"]])
    assert abs(_per_date_ic(long.loc[test, "date"], pred2, y_sh[test.to_numpy()])) < 0.1
