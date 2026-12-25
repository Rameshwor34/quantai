"""Point-in-time universe management.

Membership intervals are applied to weights and return panels so that no ticker can
be traded outside its membership dates. `survivors_only` builds the biased universe
(today's members backfilled through history) used as the optimistic ladder cell.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd


def _as_ts(d: object) -> pd.Timestamp:
    ts = pd.Timestamp(d)
    if pd.isna(ts) or ts.tz is not None:
        raise ValueError("membership dates must be nonmissing timezone-naive calendar dates")
    return ts.normalize()


@dataclass
class PointInTimeUniverse:
    """Membership intervals per ticker: ``intervals[ticker] = [(start, end), ...]``.

    ``end=None`` means the ticker is still listed. Dates are inclusive.
    """

    intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]] = field(default_factory=dict)

    @classmethod
    def from_intervals(cls, frame: pd.DataFrame) -> PointInTimeUniverse:
        """Build from a frame with columns ``ticker, start, end`` (end may be NaT/None)."""
        from quantai.data.audit import membership_check

        if "end" not in frame.columns:
            frame = frame.assign(end=None)
        checked = membership_check(frame)
        if not checked["passed"]:
            raise ValueError(f"invalid membership intervals: {checked['issues']}")
        intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]] = {}
        for row in frame.itertuples(index=False):
            ticker = str(row.ticker)
            start = _as_ts(row.start)
            end_raw = getattr(row, "end", None)
            end = None if end_raw is None or pd.isna(end_raw) or end_raw in ("", "NaT") else _as_ts(end_raw)
            intervals.setdefault(ticker, []).append((start, end))
        return cls(intervals)

    @classmethod
    def from_snapshots(
        cls,
        snapshots: Mapping[object, Iterable[str]],
        end: object | None = None,
    ) -> PointInTimeUniverse:
        """Build from dated membership snapshots (membership holds until the next snapshot).

        Intra-year changes must be patched by adding snapshots (e.g. fja05680/sp500).
        """
        dates = sorted(_as_ts(d) for d in snapshots)
        if len(set(dates)) != len(dates):
            raise ValueError("duplicate normalized snapshot dates")
        if not dates:
            return cls({})
        lookup = {_as_ts(k): set(map(str, v)) for k, v in snapshots.items()}
        intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]] = {}
        end_ts = _as_ts(end) if end is not None else None
        if end_ts is not None and end_ts < dates[-1]:
            raise ValueError("snapshot end precedes final snapshot")
        for i, d in enumerate(dates):
            # Intervals are inclusive: previous membership expires before the new snapshot.
            nxt = dates[i + 1] - pd.Timedelta(days=1) if i + 1 < len(dates) else end_ts
            for ticker in lookup[d]:
                intervals.setdefault(ticker, []).append((d, nxt))
        return cls(intervals)

    def tickers(self) -> list[str]:
        return sorted(self.intervals)

    def is_member(self, ticker: str, when: object) -> bool:
        ts = _as_ts(when)
        for start, end in self.intervals.get(str(ticker), []):
            if ts >= start and (end is None or ts <= end):
                return True
        return False

    def members(self, when: object) -> set[str]:
        ts = _as_ts(when)
        out: set[str] = set()
        for ticker, spans in self.intervals.items():
            for start, end in spans:
                if ts >= start and (end is None or ts <= end):
                    out.add(ticker)
                    break
        return out

    def current_members(self, asof: object) -> set[str]:
        return self.members(asof)

    def mask_frame(
        self,
        panel: pd.DataFrame,
        fill: float = np.nan,
        dates: pd.DatetimeIndex | None = None,
    ) -> pd.DataFrame:
        """Return a copy of a wide (date x ticker) panel with non-members masked."""
        idx = pd.DatetimeIndex(dates if dates is not None else panel.index)
        if idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.is_monotonic_increasing:
            raise ValueError("panel dates must be unique, increasing, nonmissing and timezone-naive")
        if not panel.columns.is_unique or not all(isinstance(t, str) and t.strip() for t in panel.columns):
            raise ValueError("panel tickers must be unique nonempty strings")
        if dates is not None and not pd.DatetimeIndex(panel.index).equals(idx):
            raise ValueError("explicit dates must match ordered panel observation labels")
        mask = pd.DataFrame(False, index=idx, columns=panel.columns)
        idx_norm = idx.normalize()
        for ticker in panel.columns:
            spans = self.intervals.get(str(ticker), [])
            col = np.zeros(len(idx_norm), dtype=bool)
            for start, end in spans:
                s = start
                e = end if end is not None else idx_norm.max() + pd.Timedelta(days=1)
                col |= np.asarray((idx_norm >= s) & (idx_norm <= e))
            mask[str(ticker)] = col
        if panel.index.equals(idx):
            out = panel.where(mask)
        else:
            out = panel.copy()
            out.loc[:, :] = panel.values
            out = out.where(mask.values)
        return out.astype(float).fillna(fill) if fill == fill else out

    def apply_to_weights(self, weights: pd.DataFrame, fill: float = 0.0) -> pd.DataFrame:
        """Zero out weights of tickers outside their membership dates."""
        masked = self.mask_frame(weights, fill=fill)
        return masked.reindex(index=weights.index, columns=weights.columns)

    def survivors_only(self, all_dates: Iterable[object], asof: object | None = None) -> PointInTimeUniverse:
        """Biased universe: tickers listed at ``asof`` backfilled over the whole sample."""
        dates = sorted(_as_ts(d) for d in all_dates)
        if not dates:
            return PointInTimeUniverse({})
        ref = _as_ts(asof) if asof is not None else dates[-1]
        current = [t for t in self.tickers() if any(
            end is None or end >= ref for _, end in self.intervals[t]
        ) and self.is_member(t, ref)]
        return PointInTimeUniverse({t: [(dates[0], dates[-1])] for t in current})

    def coverage_report(self, panel: pd.DataFrame) -> dict:
        """Per-year data availability of point-in-time members (coverage %)."""
        idx = pd.DatetimeIndex(panel.index)
        if idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.is_monotonic_increasing:
            raise ValueError("coverage dates must be unique, increasing and timezone-naive")
        if not panel.columns.is_unique:
            raise ValueError("coverage tickers must be unique")
        years: dict[str, dict] = {}
        # Count every supplied session, including memberships without a corresponding price column.
        index_dates = idx.normalize()
        for year in sorted(set(idx.year)):
            positions = np.flatnonzero(idx.year == year)
            dates = index_dates[positions]
            member_slots = present_slots = 0
            missing = set()
            for ticker, spans in self.intervals.items():
                eligible = np.zeros(len(positions), dtype=bool)
                for start, end in spans:
                    eligible |= np.asarray((dates >= start) & ((dates <= end) if end is not None else True))
                member_slots += int(eligible.sum())
                if ticker in panel.columns:
                    prices = pd.to_numeric(panel[ticker].iloc[positions], errors="coerce").to_numpy(dtype=float, na_value=np.nan)
                    present = eligible & np.isfinite(prices)
                    present_slots += int(present.sum())
                else:
                    present = np.zeros(len(positions), dtype=bool)
                if np.any(eligible & ~present):
                    missing.add(ticker)
            years[str(year)] = {
                "coverage_pct": round(100.0 * present_slots / member_slots, 2) if member_slots else None,
                "member_slots": member_slots,
                "present_slots": present_slots,
                "missing_tickers": len(missing),
                "sessions": len(positions),
            }
        return years


def intervals_from_long(panel_long: pd.DataFrame, ticker_col: str = "ticker") -> pd.DataFrame:
    """Derive listing intervals (start, end) from a long panel with a date column."""
    rows = []
    for ticker, grp in panel_long.groupby(ticker_col):
        dates = pd.to_datetime(grp["date"])
        rows.append({"ticker": ticker, "start": dates.min(), "end": dates.max()})
    return pd.DataFrame(rows)


def no_trade_mask(weights: pd.DataFrame, universe: PointInTimeUniverse) -> pd.DataFrame:
    """Boolean frame: True where a ticker's weight is allowed (member on that date)."""
    masked = universe.mask_frame(weights, fill=0.0)
    return (masked != 0.0) | (weights == 0.0)


def check_universe_violations(weights: pd.DataFrame, universe: PointInTimeUniverse) -> int:
    """Count (date, ticker) slots with a non-zero weight outside membership."""
    violations = 0
    for d in weights.index:
        mem = universe.members(d)
        for t in weights.columns:
            w = weights.at[d, t]
            if pd.notna(w) and abs(float(w)) > 1e-12 and t not in mem:
                violations += 1
    return violations


def snapshot_dates_example() -> dict[date, list[str]]:
    return {}
