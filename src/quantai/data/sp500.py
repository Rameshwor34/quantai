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


def _calendar_date(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    if pd.isna(ts) or ts.tz is not None or ts != ts.normalize():
        raise ValueError("history requires timezone-naive calendar dates")
    return ts


def _validate_history(history: pd.DataFrame) -> None:
    dates = pd.DatetimeIndex(history["date"])
    if dates.empty or dates.hasnans or dates.tz is not None or not dates.equals(dates.normalize()):
        raise ValueError("history requires nonempty calendar dates")
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("history dates must be unique and increasing")
    for members in history["members"]:
        if not isinstance(members, frozenset) or not members or not all(
            isinstance(t, str) and t and t == t.strip() for t in members
        ):
            raise ValueError("invalid snapshot membership set")


def read_history(path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"date": str, "tickers": str})
    df["date"] = [_calendar_date(d) for d in df["date"]]
    snapshots = []
    for raw in df["tickers"]:
        if not isinstance(raw, str):
            raise ValueError("missing constituent list")
        labels = [t.strip() for t in raw.split(",")]
        if any(not t for t in labels) or len(labels) != len(set(labels)):
            raise ValueError("blank or duplicate ticker in historical snapshot")
        snapshots.append(frozenset(labels))
    df["members"] = snapshots
    out = df.sort_values("date").reset_index(drop=True)[["date", "members"]]
    _validate_history(out)
    return out


def members_on(history: pd.DataFrame, when, *, known_through=None) -> frozenset[str]:
    """Last effective snapshot on/before date; optional independent observation cutoff.

    The cutoff describes the vintage known to the caller. It does not establish actual
    historical publication latency, which the source does not provide.
    """
    _validate_history(history)
    when = _calendar_date(when)
    if known_through is not None and when > _calendar_date(known_through):
        raise ValueError("requested membership date is beyond known history coverage")
    prior = history[history["date"] <= when]
    if prior.empty:
        return frozenset()
    return prior["members"].iloc[-1]


def historical_members(history: pd.DataFrame, start, end) -> set[str]:
    """Every ticker that was a member at any time in [start, end] (not only today's members)."""
    start, end = _calendar_date(start), _calendar_date(end)
    if end < start:
        raise ValueError("history range end precedes start")
    inside = history[(history["date"] > start) & (history["date"] <= end)]["members"].tolist()
    sets = [members_on(history, start), *inside]
    return set().union(*sets) if sets else set()


def membership_intervals(history: pd.DataFrame, tickers: set[str] | None = None, end=None) -> pd.DataFrame:
    """Inclusive intervals, optionally truncated to an explicit as-of coverage end."""
    _validate_history(history)
    cutoff = _calendar_date(end) if end is not None else None
    if cutoff is not None:
        history = history[history["date"] <= cutoff]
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
    for t, start_idx in open_since.items():
        rows.append((t, dates[start_idx], cutoff))
    out = pd.DataFrame(rows, columns=["ticker", "start", "end"]).sort_values(["ticker", "start"]).reset_index(drop=True)
    out["start"] = pd.to_datetime(out["start"]).dt.date.astype(str)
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
