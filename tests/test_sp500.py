"""Point-in-time S&P 500 universe: no current-members-only shortcut."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from quantai.data.sp500 import (
    choose_candidates,
    coverage_by_year,
    historical_members,
    members_on,
    membership_intervals,
    read_history,
)


def _history(tmp_path: Path) -> pd.DataFrame:
    p = tmp_path / "h.csv"
    pd.DataFrame(
        {
            "date": ["2015-06-01", "2016-03-01", "2018-07-02", "2020-01-02"],
            "tickers": ["AAA,BBB,OLD", "AAA,BBB,OLD", "AAA,BBB,NEW", "AAA,NEW,LATE"],
        }
    ).to_csv(p, index=False)
    return read_history(p)


def test_historical_members_include_names_that_left(tmp_path: Path):
    h = _history(tmp_path)
    cands = historical_members(h, "2016-01-01", "2021-01-01")
    assert cands == {"AAA", "BBB", "OLD", "NEW", "LATE"}
    assert members_on(h, "2021-01-01") == frozenset({"AAA", "NEW", "LATE"})
    assert members_on(h, "2015-01-01") == frozenset()


def test_intervals_close_on_last_listed_snapshot(tmp_path: Path):
    mem = membership_intervals(_history(tmp_path))
    rows = {r.ticker: (r.start, r.end) for r in mem.itertuples()}
    assert rows["OLD"] == ("2015-06-01", "2018-07-01")
    assert rows["BBB"] == ("2015-06-01", "2020-01-01")
    assert rows["NEW"][0] == "2018-07-02" and pd.isna(rows["NEW"][1])
    assert pd.isna(rows["AAA"][1])
    # consistent with members_on: a member on the interval's last day, not on the next day
    h = _history(tmp_path)
    assert "BBB" in members_on(h, "2020-01-01") and "BBB" not in members_on(h, "2020-01-02")


def test_coverage_report_counts_missing_prices(tmp_path: Path):
    cov = coverage_by_year(_history(tmp_path), priced={"AAA", "NEW"}, years=range(2016, 2021))
    by_year = {c["year"]: c for c in cov}
    assert by_year[2016]["members"] == 3 and by_year[2016]["priced"] == 1
    assert by_year[2020]["coverage_pct"] == round(100 * 2 / 3, 1)


def test_choose_candidates_is_seeded_not_alphabetical():
    cands = {f"T{i:03d}" for i in range(100)}
    a = choose_candidates(cands, 10, seed=42)
    assert a == choose_candidates(cands, 10, seed=42)
    assert a != sorted(cands)[:10]
    assert choose_candidates(cands, None) == sorted(cands)
