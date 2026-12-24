"""Real equity panel: renamed, reused and missing symbols, and days on which vendors contradict each other."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.equities import (
    RENAMES,
    SYMBOL_PERIODS,
    choose_series,
    neutralise_conflicts,
    panel_coverage,
    splice_periods,
)

DAYS = pd.bdate_range("2016-01-04", periods=300)
ALL = [(DAYS[0], None)]


def _walk(seed: int, index=DAYS) -> pd.Series:
    r = np.random.default_rng(seed).normal(0, 0.01, len(index))
    return pd.Series(100 * np.exp(np.cumsum(r)), index=index)


def test_reused_symbol_is_rejected_when_vendors_disagree():
    c = choose_series(_walk(1), _walk(2), ALL)
    assert c.source == "secondary" and "different company" in c.reason


def test_same_company_survives_one_badly_adjusted_spin_off_day():
    truth = _walk(1)
    primary, secondary = truth.copy(), truth.copy()
    primary.iloc[:100] *= 0.6  # over-adjusted before the spin-off
    secondary.iloc[:100] *= 1.27  # not adjusted
    assert choose_series(primary, secondary, ALL).source == "primary"


def test_disagreement_before_membership_is_ignored():
    """An older company under the same symbol says nothing about the current index member."""
    joined = DAYS[250]
    a, b = _walk(1), _walk(2)
    c = choose_series(a, b.loc[: DAYS[200]], [(joined, None)])
    assert c.source == "primary"


def test_prices_outside_membership_do_not_count():
    left = DAYS[50]
    reused_later = _walk(1).loc[DAYS[100]:]
    assert choose_series(reused_later, None, [(DAYS[0], left)]).source is None
    assert choose_series(reused_later, _walk(2), [(DAYS[0], left)]).source == "secondary"


def test_conflict_day_is_neutralised_and_other_returns_are_untouched():
    truth = _walk(1)
    bad = truth.copy()
    bad.iloc[:100] *= 0.6
    fixed, found = neutralise_conflicts(bad, truth)
    assert [f["date"] for f in found] == [DAYS[100].date().isoformat()]
    r_fixed, r_truth = fixed.pct_change(), truth.pct_change()
    assert r_fixed.iloc[100] == pytest.approx(0.0, abs=1e-12)
    keep = np.arange(len(DAYS)) != 100
    np.testing.assert_allclose(r_fixed[keep].dropna(), r_truth[keep].dropna(), atol=1e-12)


def test_gap_in_one_vendor_is_not_a_conflict():
    truth = pd.Series(100 * 1.03 ** np.arange(len(DAYS)), index=DAYS)
    fixed, found = neutralise_conflicts(truth, truth.drop(DAYS[100:104]))
    assert found == []
    pd.testing.assert_series_equal(fixed, truth)


def test_splice_joins_successive_companies_without_a_seam_return():
    idx = pd.bdate_range("2020-02-03", "2020-04-01")
    frames = {s: pd.DataFrame({"date": idx, "close": _walk(i, idx).to_numpy(), "volume": 1.0})
              for i, s in enumerate(("TT", "IR"), 1)}
    out = splice_periods("IR", frames).set_index("date")["close"]
    assert out.index.is_monotonic_increasing and out.index.is_unique
    r = out.pct_change()
    assert r.loc["2020-03-03"] == pytest.approx(0.0, abs=1e-12)
    tt = frames["TT"].set_index("date")["close"].pct_change()
    np.testing.assert_allclose(r.loc[:"2020-03-02"].dropna(), tt.loc[:"2020-03-02"].dropna(), atol=1e-12)


def test_unserved_period_stays_empty():
    idx = pd.bdate_range("2017-08-01", "2017-10-02")
    dd = pd.DataFrame({"date": idx, "close": 50.0, "volume": 1.0})
    assert splice_periods("DD", {"DD": dd})["date"].min() == pd.Timestamp("2017-09-01")


def test_symbol_tables_are_consistent():
    assert all(k != v for k, v in RENAMES.items())
    assert not set(RENAMES) & set(SYMBOL_PERIODS)


def test_coverage_counts_priced_days_not_tickers():
    cal = pd.bdate_range("2020-01-01", "2020-12-31")
    half = cal[: len(cal) // 2]
    cov = panel_coverage({"A": cal, "B": half}, {"A": [(cal[0], None)], "B": [(cal[0], None)]}, cal)
    assert cov[0]["coverage_pct"] == pytest.approx(75.0, abs=0.5)
