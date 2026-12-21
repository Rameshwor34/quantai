"""Point-in-time S&P 500 universe from the fja05680/sp500 change history.

The history file has one row per change date with the full member list on that date. The guide's
rule is "never use today's members as a past universe": a real-data study must start from every
ticker that was a member at any time in the study window, including the ones that later left the
index (acquired, delisted, bankrupt, demoted). This module builds that candidate list, the
membership intervals, and a per-year coverage report that says how many of the members on each
date actually have price data, which is the survivorship number the paper must report.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def read_history(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df["members"] = [frozenset(t.strip() for t in str(s).split(",") if t.strip()) for s in df["tickers"]]
    return df.sort_values("date").reset_index(drop=True)[["date", "members"]]


def members_on(history: pd.DataFrame, when) -> frozenset[str]:
    """Members on ``when``: the last snapshot dated on or before it."""
    when = pd.Timestamp(when)
    prior = history[history["date"] <= when]
    if prior.empty:
        return frozenset()
    return prior["members"].iloc[-1]


def historical_members(history: pd.DataFrame, start, end) -> set[str]:
    """Every ticker that was a member at any time in [start, end] (not only today's members)."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    inside = history[(history["date"] > start) & (history["date"] <= end)]["members"].tolist()
    sets = [members_on(history, start), *inside]
    return set().union(*sets) if sets else set()


def membership_intervals(history: pd.DataFrame, tickers: set[str] | None = None, end=None) -> pd.DataFrame:
    """ticker, start, end intervals from the snapshots. ``end`` empty = still a member at the last snapshot.

    A ticker stays a member until the day before the first snapshot that no longer lists it, the
    same rule ``members_on`` uses (last snapshot on or before the date).
    """
    dates = history["date"].tolist()
    rows = []
    open_since: dict[str, int] = {}
    for i, mem in enumerate(history["members"]):
        mem = mem if tickers is None else (mem & tickers)
        for t in list(open_since):
            if t not in mem:
                rows.append((t, dates[open_since[t]], dates[i] - pd.Timedelta(days=1)))
                del open_since[t]
        for t in mem:
            open_since.setdefault(t, i)
    for t, s in open_since.items():
        rows.append((t, dates[s], None))
    out = pd.DataFrame(rows, columns=["ticker", "start", "end"]).sort_values(["ticker", "start"]).reset_index(drop=True)
    out["start"] = out["start"].dt.date.astype(str)
    out["end"] = [None if e is None or pd.isna(e) else pd.Timestamp(e).date().isoformat() for e in out["end"]]
    return out


def coverage_by_year(history: pd.DataFrame, priced: set[str], years: range) -> list[dict]:
    """Per year: members on the first trading day of January and the share with price data."""
    out = []
    for y in years:
        mem = members_on(history, f"{y}-01-02")
        if not mem:
            continue
        have = len(mem & priced)
        out.append({"year": y, "members": len(mem), "priced": have, "coverage_pct": round(100.0 * have / len(mem), 1)})
    return out


def choose_candidates(candidates: set[str], max_n: int | None, seed: int = 42) -> list[str]:
    """All candidates, or a seeded random subset; never an alphabetical or current-members cut."""
    ordered = sorted(candidates)
    if max_n is None or max_n >= len(ordered):
        return ordered
    rng = np.random.default_rng(seed)
    return sorted(rng.choice(ordered, size=max_n, replace=False).tolist())
