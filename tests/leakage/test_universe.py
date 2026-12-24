"""Leakage test 6/6 — Universe.

No ticker may trade outside its point-in-time membership dates, and a delisted
ticker must not stay alive through price drift.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import run_backtest
from quantai.backtest.models import (
    FEATURE_COLUMNS,
    make_long_frame,
    momentum_scores,
    oof_to_scores_wide,
    run_ml_oof,
    scores_to_weights,
)
from quantai.data.pit import PointInTimeUniverse, check_universe_violations
from quantai.validate.purge import PurgedWalkForward


def _universe():
    frame = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB", "CCC"],
            "start": [pd.Timestamp("2021-01-04"), pd.Timestamp("2021-04-01"), pd.Timestamp("2021-01-04")],
            "end": [pd.Timestamp("2021-03-31"), pd.NaT, pd.NaT],
        }
    )
    return PointInTimeUniverse.from_intervals(frame)


def test_membership_dates_are_respected():
    uni = _universe()
    assert uni.members("2021-02-01") == {"AAA", "CCC"}
    assert uni.members("2021-04-15") == {"BBB", "CCC"}
    assert uni.is_member("AAA", "2021-03-31")
    assert not uni.is_member("AAA", "2021-04-01")
    assert not uni.is_member("BBB", "2021-02-01")


def test_apply_to_weights_zeroes_non_members_and_flags_nothing():
    uni = _universe()
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    cols = ["AAA", "BBB", "CCC"]
    weights = pd.DataFrame(1.0 / 3.0, index=dates, columns=cols)
    # Raw weights violate the universe (all tickers held on all dates).
    assert check_universe_violations(weights, uni) > 0

    masked = uni.apply_to_weights(weights, fill=0.0)
    assert check_universe_violations(masked, uni) == 0
    assert (masked.loc["2021-04-05":, "AAA"] == 0.0).all()
    assert (masked.loc[:"2021-03-31", "BBB"] == 0.0).all()
    assert (masked.loc[:, "CCC"] == 1.0 / 3.0).all()


def test_mask_frame_keeps_nan_hold_rows():
    uni = _universe()
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    cols = ["AAA", "BBB", "CCC"]
    weights = pd.DataFrame(np.nan, index=dates, columns=cols)
    weights.iloc[0] = [1.0, 0.0, 0.0]
    masked = uni.mask_frame(weights, fill=np.nan)
    assert masked.iloc[0]["AAA"] == 1.0
    assert np.isnan(masked.iloc[1]["AAA"])  # hold row stays a hold row


def test_delisted_ticker_is_liquidated_and_cannot_drift():
    uni = _universe()
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    cols = ["AAA", "BBB", "CCC"]
    # A weight row at day d is applied at the next trading day, so it may only hold
    # tickers that are members on that application day (point-in-time, one-bar delay).
    w = pd.DataFrame(np.nan, index=dates, columns=cols)
    for i in range(len(dates) - 1):
        mem = sorted(uni.members(dates[i + 1]))
        w.loc[dates[i], [c for c in cols if c in mem]] = 1.0 / len(mem)

    # Returns: AAA keeps rising after its delisting (drift would keep it alive if not liquidated).
    returns = pd.DataFrame(0.0, index=dates, columns=cols)
    returns.loc["2021-04-01":, "AAA"] = 0.05
    returns.loc[:, "CCC"] = 0.001

    res = run_backtest(w, returns, CostModel.zero())
    held = res.weights
    after = held.loc["2021-04-01":, "AAA"]
    assert (after.abs() <= 1e-12).all(), "delisted AAA is still held after its last membership date"
    assert check_universe_violations(held, uni) == 0
    # AAA contributes nothing after its last membership day.
    contrib = (held["AAA"] * returns["AAA"]).loc["2021-04-01":]
    assert float(contrib.sum()) == pytest.approx(0.0)
    # CCC was held the whole time and earned its return every day after the first bar.
    assert float(res.gross_returns.iloc[1:].sum()) > 0.0


def test_survivors_only_is_the_biased_universe():
    uni = _universe()
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    surv = uni.survivors_only(dates, asof=pd.Timestamp("2021-06-30"))
    # BBB and CCC are listed at the as-of date and get backfilled over the whole sample.
    assert surv.tickers() == ["BBB", "CCC"]
    assert surv.is_member("BBB", "2021-01-05")
    assert not surv.is_member("AAA", "2021-01-05")


# --- Point-in-time selection: ranking, standardising, training and benchmarking on members only ---


def _index_like_panel(n_days: int = 420, n_members: int = 20, n_outside: int = 12, seed: int = 7):
    """Members for the whole sample, plus priced names that only join the index near the end."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_days)
    cols = [f"M{i:02d}" for i in range(n_members)] + [f"X{i:02d}" for i in range(n_outside)]
    rets = rng.normal(0.0, 0.01, size=(n_days, len(cols)))
    rets[:, n_members:] += 0.01  # future entrants run up before they are added: the classic selection bias
    close = pd.DataFrame(100.0 * np.exp(np.cumsum(rets, axis=0)), index=dates, columns=cols)
    volume = pd.DataFrame(rng.uniform(1e5, 1e6, size=close.shape), index=dates, columns=cols)
    member = pd.DataFrame(True, index=dates, columns=cols)
    member.iloc[: n_days - 40, n_members:] = False
    return close, volume, member


def test_non_members_never_enter_training_or_scoring_rows():
    close, volume, member = _index_like_panel()
    long = make_long_frame(close, volume, horizon=5, member=member)
    usable = np.isfinite(long[FEATURE_COLUMNS].to_numpy(dtype=float)).all(axis=1)
    flags = member.stack().rename("member").rename_axis(["date", "ticker"]).reset_index()
    joined = long.merge(flags, on=["date", "ticker"], how="left")
    assert usable.sum() > 0
    assert joined.loc[usable, "member"].all(), "a non-member row is usable for training or scoring"


def test_member_features_do_not_depend_on_non_member_prices():
    close, volume, member = _index_like_panel()
    changed = close.copy()
    outside = [c for c in close.columns if c.startswith("X")]
    changed[outside] = changed[outside] * np.linspace(1.0, 50.0, len(close))[:, None]
    a = make_long_frame(close, volume, horizon=5, member=member)
    b = make_long_frame(changed, volume, horizon=5, member=member)
    cut = close.index[-41]
    keep = (a["date"] <= cut) & a["ticker"].str.startswith("M")
    np.testing.assert_allclose(
        a.loc[keep, FEATURE_COLUMNS].to_numpy(dtype=float), b.loc[keep, FEATURE_COLUMNS].to_numpy(dtype=float)
    )


@pytest.mark.parametrize("model", ["ridge", "lstm"])
def test_out_of_fold_scores_exist_for_members_only(model):
    close, volume, member = _index_like_panel()
    folds = PurgedWalkForward(n_folds=2, label_horizon=5, min_train_frac=0.7).split(len(close))
    long = make_long_frame(close, volume, horizon=5, member=member)
    oof = run_ml_oof(model, long, folds, close=close, volume=volume, member=member, label_horizon=5, tune=False)
    wide = oof_to_scores_wide(oof.predictions, close)
    assert wide.notna().to_numpy().sum() > 0
    assert not (wide.notna() & ~member).to_numpy().any()


def test_point_in_time_book_is_fully_invested_and_dollar_neutral():
    """Ranking all priced names and zeroing non-members afterwards leaves a lopsided, under-invested book."""
    close, _, member = _index_like_panel()
    scores = momentum_scores(close)
    late = scores.index[300:360]
    old = scores_to_weights(scores).where(member, 0.0).loc[late]
    assert old.sum(axis=1).abs().max() > 0.25, "fixture should reproduce the flaw"
    new = scores_to_weights(scores.where(member)).loc[late]
    np.testing.assert_allclose(new.abs().sum(axis=1), 1.0)
    np.testing.assert_allclose(new.sum(axis=1), 0.0, atol=1e-12)
