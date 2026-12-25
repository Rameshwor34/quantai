"""Real point-in-time equity panel: two price vendors, ticker renames and an identity check.

A price source keyed by *today's* symbols fails a historical index study in three ways:

1. **Missing** — most delisted symbols are no longer served (survivorship).
2. **Renamed** — the company still trades under a new symbol, so the old one looks delisted
   (``FB`` -> ``META``). ``RENAMES`` maps an index symbol to the symbol that carries its history.
3. **Reused** — the old symbol now belongs to a different company (``FB`` is an ETF today).
   Silently joining it would put another firm's returns into the index.

``choose_series`` handles all three: it only accepts prices that exist *while the ticker was a member*, and
where two vendors overlap during membership it requires their daily returns to agree before trusting the
primary. ``neutralise_conflicts`` then handles single days on which the vendors contradict each other,
which in practice are spin-offs adjusted wrongly by one or both (Danaher on 2016-07-05 is +61% in one
source and -21% in the other; neither is the return a holder earned).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Index symbol -> symbol that carries the same company's price history today. Renames and ticker
# changes only; acquisitions into another company are never mapped (the acquirer is not the target).
RENAMES: dict[str, str] = {
    "ABC": "COR", "BHI": "BKR", "MHFI": "SPGI", "ADS": "BFH", "ANTM": "ELV", "ARNC": "HWM", "BBT": "TFC", "BHGE": "BKR", "BLL": "BALL",
    "CBG": "CBRE", "CDAY": "DAY", "COG": "CTRA", "COH": "TPR", "CTL": "LUMN", "DISCA": "WBD", "DWDP": "DD",
    "ESV": "VAL", "FB": "META", "FBHS": "FBIN", "FLT": "CPAY", "GPS": "GAP", "HCP": "DOC", "HFC": "DINO",
    "HRS": "LHX", "JEC": "J", "KORS": "CPRI", "LB": "BBWI", "LUK": "JEF", "MMC": "MRSH", "MYL": "VTRS",
    "NLOK": "GEN", "PCLN": "BKNG", "PEAK": "DOC", "PKI": "RVTY", "PX": "LIN", "RE": "EG", "SYMC": "GEN",
    "TMK": "GL", "UTX": "RTX", "WLTW": "WTW", "WYN": "TNL", "WYND": "TNL",
}

# Symbols that meant different companies at different times inside the window: (from, to, source symbol).
# A ``None`` source means no free vendor serves the company that held the symbol in that period.
SYMBOL_PERIODS: dict[str, list[tuple[str | None, str | None, str | None]]] = {
    "IR": [(None, "2020-03-02", "TT"), ("2020-03-03", None, "IR")],  # Ingersoll-Rand plc is Trane today
    "DOW": [(None, "2017-08-31", "DD"), ("2019-04-02", None, "DOW")],  # old Dow's history sits under DD
    "DD": [(None, "2017-08-31", None), ("2017-09-01", None, "DD")],  # old DuPont is not served
}

# Series whose prices are unusable, found by scripts/audit_data.py and checked by hand.
EXCLUDED: dict[str, str] = {
    "PARA": "alternating one-day moves of -40% to +97% in 2023-2025: not the Nasdaq listing's prices",
}

MIN_MEMBER_DAYS = 1
MIN_OVERLAP = 60
MIN_RETURN_CORR = 0.90
CONFLICT_TOL = 0.05  # one-day return gap between vendors that marks a day as contradictory


@dataclass(frozen=True)
class Choice:
    source: str | None  # "primary", "secondary" or None (no usable prices)
    reason: str
    corr: float | None = None
    overlap: int = 0


def member_days(index: pd.DatetimeIndex, spans: list[tuple[pd.Timestamp, pd.Timestamp | None]]) -> np.ndarray:
    """True for dates inside any [start, end] interval (``end`` None = still a member)."""
    idx = pd.DatetimeIndex(index)
    ok = np.zeros(len(idx), dtype=bool)
    for start, end in spans:
        ok |= np.asarray((idx >= start) & ((idx <= end) if end is not None else True))
    return ok


def _aligned_returns(a: pd.Series, b: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Returns with identical adjacent observations in both original vendor series."""
    for series in (a, b):
        idx = series.index
        if not isinstance(idx, pd.DatetimeIndex) or idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.is_monotonic_increasing:
            raise ValueError("vendor dates must be unique increasing timezone-naive observations")
        if not np.isfinite(series.to_numpy(dtype=float, na_value=np.nan)).all() or (series <= 0).any():
            raise ValueError("vendor prices must be finite and positive")
    dates = a.index.intersection(b.index)
    pa = a.index.to_series(index=a.index).shift().reindex(dates)
    pb = b.index.to_series(index=b.index).shift().reindex(dates)
    valid = pa.notna() & pa.eq(pb)
    return a.pct_change(fill_method=None).reindex(dates)[valid], b.pct_change(fill_method=None).reindex(dates)[valid]


def return_agreement(a: pd.Series, b: pd.Series) -> tuple[float | None, int]:
    """Rank correlation on matched return intervals, not compressed common-date prices."""
    ra, rb = _aligned_returns(a, b)
    n = len(ra)
    if n < 3 or ra.std() < 1e-12 or rb.std() < 1e-12:
        return None, n
    corr = float(ra.corr(rb, method="spearman"))
    return (corr if np.isfinite(corr) else None), n


def neutralise_conflicts(
    chosen: pd.Series, other: pd.Series | None, tol: float = CONFLICT_TOL,
    *, eligible_endpoints: pd.DatetimeIndex | None = None
) -> tuple[pd.Series, list[dict]]:
    """Apply an explicit zero-return sensitivity assumption, not an observed correction."""
    if not np.isfinite(tol) or tol < 0:
        raise ValueError("conflict tolerance must be finite and nonnegative")
    if other is None or other.empty:
        return chosen, []
    ra, rb = _aligned_returns(chosen, other)
    bad = ra.index[(ra - rb).abs() > tol]
    if eligible_endpoints is not None:
        bad = bad.intersection(eligible_endpoints)
    out = chosen.astype(float).copy()
    records = []
    for d in bad:
        previous = chosen.index[chosen.index.get_loc(d) - 1]
        ratio = out.loc[d] / out.loc[previous]
        out.loc[out.index < d] *= ratio
        records.append({"date": d.date().isoformat(), "previous_date": previous.date().isoformat(),
                        "return_kept": round(float(ra[d]), 4), "return_other": round(float(rb[d]), 4),
                        "assumed_return": 0.0, "treatment": "unresolved_vendor_conflict_zero_sensitivity"})
    return out, records


def splice_periods(
    ticker: str, frames: Mapping[str, pd.DataFrame | None]
) -> pd.DataFrame | None:
    """Join the companies that held one symbol in turn. No return is computed across the join."""
    parts = []
    for start, end, symbol in SYMBOL_PERIODS[ticker]:
        f = frames.get(symbol) if symbol else None
        if f is None or f.empty:
            continue
        lo = pd.Timestamp(start) if start else f["date"].min()
        hi = pd.Timestamp(end) if end else f["date"].max()
        part = f[(f["date"] >= lo) & (f["date"] <= hi)].copy().sort_values("date")
        if part["date"].duplicated().any() or part["date"].isna().any() or not np.isfinite(part["close"]).all() or (part["close"] <= 0).any():
            raise ValueError("invalid or duplicate source prices at identity splice")
        part["source_symbol"] = symbol
        part["source_close"] = part["close"]
        part["identity_seam"] = False
        part["seam_return_assumed"] = False
        parts.append(part)
    parts = [p for p in parts if len(p)]
    if not parts:
        return None
    for i in range(len(parts) - 2, -1, -1):  # scale earlier parts so the seam itself is a zero return
        parts[i]["close"] *= float(parts[i + 1]["close"].iloc[0]) / float(parts[i]["close"].iloc[-1])
    for part in parts[1:]:
        part.loc[part.index[0], ["identity_seam", "seam_return_assumed"]] = True
    out = pd.concat(parts, ignore_index=True)
    if out["date"].duplicated().any() or not out["date"].is_monotonic_increasing:
        raise ValueError("identity periods overlap or are out of order")
    return out


def choose_series(
    primary: pd.Series | None,
    secondary: pd.Series | None,
    spans: list[tuple[pd.Timestamp, pd.Timestamp | None]],
) -> Choice:
    """Pick the vendor for one index ticker. Series are closes indexed by date."""
    def days(s: pd.Series | None) -> int:
        return 0 if s is None or s.empty else int(member_days(s.index, spans).sum())

    n_p, n_s = days(primary), days(secondary)
    corr, overlap = None, 0
    if n_p and n_s:  # each spell is separate; no synthetic return across a membership break
        pairs = [_aligned_returns(primary[member_days(primary.index, [span])],
                                  secondary[member_days(secondary.index, [span])]) for span in spans]
        ra = pd.concat([p[0] for p in pairs])
        rb = pd.concat([p[1] for p in pairs])
        overlap = len(ra)
        if overlap >= 3 and ra.std() >= 1e-12 and rb.std() >= 1e-12:
            value = float(ra.corr(rb, method="spearman"))
            corr = value if np.isfinite(value) else None
    if n_p >= MIN_MEMBER_DAYS:
        if overlap >= MIN_OVERLAP and corr is not None and corr < MIN_RETURN_CORR:
            if n_s >= MIN_MEMBER_DAYS:
                return Choice("secondary", "different company suspected: vendor returns disagree (identity unverified)", corr, overlap)
            return Choice(None, "vendors disagree and no second source during membership", corr, overlap)
        reason = "matched vendor returns agree" if overlap >= MIN_OVERLAP and corr is not None else "identity unverified (insufficient informative overlap)"
        return Choice("primary", reason, corr, overlap)
    if n_s >= MIN_MEMBER_DAYS:
        return Choice("secondary", "primary has no prices during membership", corr, overlap)
    return Choice(None, "no prices during membership in either source", corr, overlap)


def read_kaggle_us_stock(folder: Path, ticker: str) -> pd.DataFrame | None:
    """One symbol from borismarjanovic/price-volume-data-for-all-us-stocks-etfs (adjusted, to Nov 2017)."""
    p = Path(folder) / f"{ticker.lower().replace('.', '-')}.us.txt"
    if not p.exists() or p.stat().st_size == 0:
        return None
    df = pd.read_csv(p, usecols=["Date", "Close", "Volume"], parse_dates=["Date"])
    df = df.rename(columns={"Date": "date", "Close": "close", "Volume": "volume"})
    return df[df["close"] > 0].drop_duplicates("date").sort_values("date").reset_index(drop=True)


def spans_by_ticker(membership: pd.DataFrame) -> dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]]:
    out: dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]] = {}
    for r in membership.itertuples(index=False):
        end = None if r.end is None or pd.isna(r.end) else pd.Timestamp(r.end)
        out.setdefault(str(r.ticker), []).append((pd.Timestamp(r.start), end))
    return out


def panel_coverage(
    close_dates: Mapping[str, pd.DatetimeIndex],
    spans: Mapping[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]],
    calendar: pd.DatetimeIndex,
) -> list[dict]:
    """Per year: share of (member, day) slots that have a price *on that day*.

    Stricter than counting tickers with any data: a ticker whose prices stop two years before it
    leaves the index is missing for those two years, and this says so.
    """
    cal = pd.DatetimeIndex(calendar)
    need = np.zeros(len(cal))
    have = np.zeros(len(cal))
    for t, sp in spans.items():
        mem = member_days(cal, sp)
        need += mem
        if t in close_dates:
            have += mem & cal.isin(close_dates[t])
    rows = []
    for y in sorted(set(cal.year)):
        k = cal.year == y
        rows.append({
            "year": int(y),
            "members_avg": round(float(need[k].mean()), 1),
            "priced_avg": round(float(have[k].mean()), 1),
            "coverage_pct": round(100.0 * float(have[k].sum()) / float(need[k].sum()), 1) if need[k].sum() else None,
            "member_slots": int(need[k].sum()), "priced_slots": int(have[k].sum()),
            "missing_member_slots": int(need[k].sum() - have[k].sum()),
        })
    return rows
