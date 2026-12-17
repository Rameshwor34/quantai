"""Leakage test 1/6 — Truncation.

Features at time t must be identical when all rows after t are deleted.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.backtest.models import FEATURE_COLUMNS, compute_features, make_long_frame


def test_features_are_identical_after_truncation(panel):
    close, volume = panel
    horizon = 5
    cut = 400  # keep rows 0..cut; delete everything after
    full = make_long_frame(close, volume, horizon=horizon)
    trunc = make_long_frame(close.iloc[: cut + 1], volume.iloc[: cut + 1], horizon=horizon)

    last_date = close.index[cut]
    full_part = full[full["date"] <= last_date].reset_index(drop=True)
    trunc_part = trunc[trunc["date"] <= last_date].reset_index(drop=True)

    assert len(full_part) == len(trunc_part) > 0
    for col in FEATURE_COLUMNS:
        a = full_part[col].to_numpy(dtype=float)
        b = trunc_part[col].to_numpy(dtype=float)
        assert np.allclose(a, b, rtol=0.0, atol=1e-12, equal_nan=True), f"feature {col} changed after truncation"


def test_sigma_and_adv_are_causal(panel):
    close, volume = panel
    cut = 350
    full_sig, full_adv = None, None
    # compute_features / make_long_frame both expose sigma and adv; compare rows <= cut.
    from quantai.backtest.models import cost_inputs

    full_sig, full_adv = cost_inputs(close, volume)
    tr_sig, tr_adv = cost_inputs(close.iloc[: cut + 1], volume.iloc[: cut + 1])
    pd.testing.assert_frame_equal(full_sig.iloc[: cut + 1], tr_sig)
    pd.testing.assert_frame_equal(full_adv.iloc[: cut + 1], tr_adv)


def test_rolling_features_do_not_move_when_future_changes(panel):
    """Changing prices after t must not change any feature at or before t."""
    close, volume = panel
    cut = 380
    feats_a = compute_features(close, volume)
    close_b = close.copy()
    close_b.iloc[cut + 1 :] *= 3.0  # wild future move
    feats_b = compute_features(close_b, volume)
    for name in ("ret_1d", "ret_5d", "ret_21d", "ret_63d", "mom_12_1", "vol_21d", "vol_63d", "ma_gap_21"):
        a = feats_a[name].iloc[: cut + 1].to_numpy(dtype=float)
        b = feats_b[name].iloc[: cut + 1].to_numpy(dtype=float)
        assert np.allclose(a, b, rtol=0.0, atol=1e-12, equal_nan=True), f"{name} uses future data"

    # Labels are allowed to depend on the future: the label at t uses close[t+horizon].
    lab_a = (close.shift(-5) / close - 1.0).iloc[cut]
    lab_b = (close_b.shift(-5) / close_b - 1.0).iloc[cut]
    assert not np.allclose(lab_a.fillna(0.0), lab_b.fillna(0.0))
