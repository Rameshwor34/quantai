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
from quantai.data.pit import PointInTimeUniverse, check_universe_violations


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
