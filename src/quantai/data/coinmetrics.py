"""Real public data from the Coin Metrics community archive (github.com/coinmetrics/data).

Licence: CC BY-NC 4.0 (Coin Metrics, Inc.). Non-commercial use with attribution. Raw files stay
under ``data/`` (git-ignored) and are never committed or republished; only aggregate results ship.

Two products are built here:

1. ``btc_monthly_from_coinmetrics`` - a monthly BTC series for H4 (price return and network
   difficulty). Coin Metrics' community file has no difficulty column, but its ``HashRate``
   (TH/s) is defined from the mean daily difficulty and the block count, so the mean difficulty
   is recovered exactly as ``D = HashRate * 1e12 * 86400 / (BlkCnt * 2**32)``. A unit test pins
   this against published difficulty values (86.39 T on 2024-04-19, 18.60 T on 2021-01-01).

2. ``build_crypto_panel`` - a point-in-time crypto cross-section. Each month the universe is the
   top-N assets by trailing 30-day reported spot volume, ranked only on data available at the
   end of the previous month. Assets that stop trading (dead or delisted coins) drop out of the
   universe when their data ends, so the panel keeps the coins a survivors-only study would lose.
   Stablecoins and wrapped/duplicate tokens are removed by rules, not by hand.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

TWO_32 = float(2**32)
SECONDS_PER_DAY = 86_400.0

LICENCE = "CC-BY-NC-4.0"
SOURCE = "Coin Metrics community data archive, github.com/coinmetrics/data (csv/<asset>.csv)"

# Columns used from each per-asset file.
PRICE_COL = "PriceUSD"
VOLUME_COL = "volume_reported_spot_usd_1d"


# ---------------------------------------------------------------------------
# BTC monthly series for H4
# ---------------------------------------------------------------------------

def difficulty_from_hashrate(hashrate_ths: pd.Series | np.ndarray, blocks: pd.Series | np.ndarray) -> np.ndarray:
    """Mean daily difficulty from Coin Metrics' HashRate (TH/s) and daily block count."""
    h = np.asarray(hashrate_ths, dtype=float)
    b = np.asarray(blocks, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        d = h * 1e12 * SECONDS_PER_DAY / (b * TWO_32)
    return np.where(np.isfinite(d) & (b > 0) & (h > 0), d, np.nan)


def read_btc_daily(path: str | Path) -> pd.DataFrame:
    """Daily BTC frame with date, price, hashrate, blocks and recovered difficulty."""
    df = pd.read_csv(path, usecols=["time", PRICE_COL, "HashRate", "BlkCnt"])
    df = df.rename(columns={"time": "date", PRICE_COL: "price", "HashRate": "hashrate_ths", "BlkCnt": "blocks"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["price", "hashrate_ths", "blocks"]).sort_values("date").reset_index(drop=True)
    df["difficulty"] = difficulty_from_hashrate(df["hashrate_ths"], df["blocks"])
    return df.dropna(subset=["difficulty"]).reset_index(drop=True)


def btc_monthly_from_daily(daily: pd.DataFrame, *, complete_months_only: bool = True) -> pd.DataFrame:
    """Month-end price, month-mean difficulty and the monthly price return.

    ``difficulty`` is the mean of the daily (block-weighted) difficulty within the calendar month,
    which smooths the 2016-block adjustment calendar. ``ret_price`` is the month-end to month-end
    simple return. An incomplete final month is dropped so the last change is not biased.
    """
    d = daily.copy()
    d["date"] = pd.to_datetime(d["date"])
    if d["date"].isna().any() or d["date"].dt.tz is not None or (d["date"] != d["date"].dt.normalize()).any() or d["date"].duplicated().any():
        raise ValueError("daily BTC observations require unique timezone-naive calendar dates")
    d = d.sort_values("date")
    for col in ("price", "difficulty", "blocks"):
        d[col] = pd.to_numeric(d[col], errors="coerce")
        if not np.isfinite(d[col]).all() or (d[col] <= 0).any():
            raise ValueError(f"daily BTC {col} must be finite and positive")
    d["month"] = d["date"].dt.to_period("M")
    g = d.groupby("month")
    out = pd.DataFrame(
        {
            "price": g["price"].last(),
            "difficulty": g.apply(lambda x: float(np.average(x["difficulty"], weights=x["blocks"])), include_groups=False),
            "n_days": g["date"].count(),
            "last_date": g["date"].max(),
        }
    )
    if complete_months_only and len(out):
        complete = out["n_days"].to_numpy() == out.index.days_in_month
        # Only boundary partial months may be discarded. A missing interior month
        # or day would silently turn a multi-month difference into a monthly one.
        if not complete[0]:
            out = out.iloc[1:]
            complete = complete[1:]
        if len(out) and not complete[-1]:
            out = out.iloc[:-1]
            complete = complete[:-1]
        if not complete.all() or (len(out) > 1 and not np.all(np.diff(out.index.asi8) == 1)):
            raise ValueError("BTC monthly history contains incomplete interior months")
    out["ret_price"] = out["price"].pct_change(fill_method=None)
    out = out.reset_index()
    out["month"] = out["month"].dt.to_timestamp()
    return out[["month", "price", "difficulty", "ret_price", "n_days"]]


# ---------------------------------------------------------------------------
# Point-in-time crypto panel
# ---------------------------------------------------------------------------

def _base_name(asset: str) -> str:
    return asset.split("_", 1)[0]


def read_asset(path: Path) -> pd.DataFrame | None:
    """Return date, close, volume for one Coin Metrics asset file, or None if it lacks the columns."""
    with open(path, encoding="utf-8") as fh:
        header = fh.readline().strip().split(",")
    if PRICE_COL not in header or VOLUME_COL not in header:
        return None
    df = pd.read_csv(path, usecols=["time", PRICE_COL, VOLUME_COL])
    df = df.rename(columns={"time": "date", PRICE_COL: "close", VOLUME_COL: "volume_usd"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]
    if df.empty:
        return None
    df["volume_usd"] = df["volume_usd"].fillna(0.0).clip(lower=0.0)
    return df.sort_values("date").reset_index(drop=True)


def is_stablecoin(close: pd.Series, *, tol: float = 0.05, share: float = 0.9) -> bool:
    """A USD-pegged asset: at least ``share`` of its prices lie within ``tol`` of 1.0."""
    c = pd.Series(close, dtype=float).dropna()
    if len(c) < 30:
        return False
    return bool(((c - 1.0).abs() <= tol).mean() >= share)


def find_duplicates(series: dict[str, pd.Series], *, min_corr: float = 0.98, min_overlap: int = 180) -> set[str]:
    """Assets whose daily log returns track another asset almost exactly (wrapped / bridged copies).

    For each pair with ``min_overlap`` common days and return correlation >= ``min_corr``, the asset
    with the shorter history is marked as a duplicate.
    """
    rets = {a: np.log(s.astype(float)).diff() for a, s in series.items()}
    names = sorted(rets)
    hist_len = {a: int(series[a].notna().sum()) for a in names}
    dup: set[str] = set()
    frame = pd.DataFrame(rets)
    for i, a in enumerate(names):
        if a in dup:
            continue
        for b in names[i + 1:]:
            if b in dup:
                continue
            pair = frame[[a, b]].dropna()
            if len(pair) < min_overlap:
                continue
            if pair[a].std() == 0 or pair[b].std() == 0:
                continue
            if float(pair[a].corr(pair[b])) >= min_corr:
                dup.add(b if hist_len[b] < hist_len[a] or (hist_len[b] == hist_len[a] and b > a) else a)
    return dup


def monthly_top_n_membership(
    volume: pd.DataFrame, *, top_n: int, start: pd.Timestamp, end: pd.Timestamp, lookback_days: int = 30,
    min_history_days: int = 60,
) -> pd.DataFrame:
    """Point-in-time membership intervals from a monthly top-N volume ranking.

    The universe for month m is ranked on the ``lookback_days`` window ending on the last day of
    month m-1, among assets with at least ``min_history_days`` of prices by then. Membership for a
    month ends early if the asset's data ends (dead coin): the interval is cut at its last price.
    Returns ticker, start, end (end empty = still a member on the last date).
    """
    vol = volume.sort_index()
    have = vol.notna()
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    last_obs = {c: vol[c].last_valid_index() for c in vol.columns}
    first_obs = {c: vol[c].first_valid_index() for c in vol.columns}
    rows: list[tuple[str, pd.Timestamp, pd.Timestamp]] = []
    for m in months:
        rank_end = m - pd.Timedelta(days=1)
        window = vol.loc[rank_end - pd.Timedelta(days=lookback_days - 1): rank_end]
        if window.empty:
            continue
        eligible = [
            c for c in vol.columns
            if first_obs[c] is not None and (rank_end - first_obs[c]).days + 1 >= min_history_days
            and last_obs[c] is not None and last_obs[c] >= rank_end
            and bool(have.loc[:rank_end, c].any())
        ]
        if not eligible:
            continue
        score = window[eligible].mean(axis=0, skipna=True).fillna(0.0)
        score = score[score > 0]
        chosen = score.sort_values(ascending=False, kind="mergesort").index[:top_n]
        m_end = min((m + pd.offsets.MonthEnd(0)), end)
        for c in chosen:
            stop = min(m_end, last_obs[c])
            if stop >= m:
                rows.append((str(c), m, stop))
    if not rows:
        return pd.DataFrame(columns=["ticker", "start", "end"])
    df = pd.DataFrame(rows, columns=["ticker", "start", "end"]).sort_values(["ticker", "start"])
    merged: list[dict] = []
    for t, g in df.groupby("ticker", sort=True):
        cur_s, cur_e = None, None
        for s, e in zip(g["start"], g["end"]):
            if cur_s is None:
                cur_s, cur_e = s, e
            elif s <= cur_e + pd.Timedelta(days=1):
                cur_e = max(cur_e, e)
            else:
                merged.append({"ticker": t, "start": cur_s, "end": cur_e})
                cur_s, cur_e = s, e
        merged.append({"ticker": t, "start": cur_s, "end": cur_e})
    out = pd.DataFrame(merged)
    out["start"] = out["start"].dt.date.astype(str)
    out["end"] = [None if e >= end else e.date().isoformat() for e in out["end"]]
    return out[["ticker", "start", "end"]].reset_index(drop=True)


def build_crypto_panel(
    csv_dir: str | Path,
    *,
    start: str = "2017-01-01",
    end: str | None = None,
    top_n: int = 40,
    assets: Iterable[str] | None = None,
) -> dict:
    """Build the long panel, membership intervals and a build report from Coin Metrics files."""
    csv_dir = Path(csv_dir)
    files = sorted(csv_dir.glob("*.csv"))
    if assets is not None:
        wanted = set(assets)
        files = [f for f in files if f.stem in wanted]
    raw: dict[str, pd.DataFrame] = {}
    for f in files:
        df = read_asset(f)
        if df is not None:
            raw[f.stem] = df
    report: dict = {"files_with_price_and_volume": len(raw)}

    # 1. one series per base asset (multi-chain token copies share a base name): keep the longest.
    by_base: dict[str, str] = {}
    for a, df in raw.items():
        b = _base_name(a)
        if b not in by_base or len(df) > len(raw[by_base[b]]):
            by_base[b] = a
    report["multichain_copies_dropped"] = sorted(set(raw) - set(by_base.values()))
    kept = {b: raw[a] for b, a in by_base.items()}

    # 2. stablecoins out.
    stables = sorted(b for b, df in kept.items() if is_stablecoin(df["close"]))
    report["stablecoins_dropped"] = stables
    for b in stables:
        kept.pop(b)

    # 3. wrapped / bridged duplicates out (return correlation >= 0.98 with a longer series).
    closes = {b: df.set_index("date")["close"] for b, df in kept.items()}
    dups = sorted(find_duplicates(closes))
    report["duplicates_dropped"] = dups
    for b in dups:
        kept.pop(b)

    t0 = pd.Timestamp(start)
    long = pd.concat([df.assign(ticker=b.upper()) for b, df in kept.items()], ignore_index=True)
    t1 = pd.Timestamp(end) if end else long["date"].max()
    long = long[(long["date"] >= t0 - pd.Timedelta(days=120)) & (long["date"] <= t1)]
    volume_wide = long.pivot_table(index="date", columns="ticker", values="volume_usd", aggfunc="last")
    close_wide = long.pivot_table(index="date", columns="ticker", values="close", aggfunc="last")
    volume_wide = volume_wide.where(close_wide.notna())
    membership = monthly_top_n_membership(volume_wide, top_n=top_n, start=t0, end=t1)
    members = set(membership["ticker"])
    panel = long[long["ticker"].isin(members) & (long["date"] >= t0)].copy()
    # The engine's cost model reads ADV in units, so store volume in units of the asset.
    panel["volume"] = panel["volume_usd"] / panel["close"]
    panel["date"] = panel["date"].dt.date.astype(str)
    panel = panel[["date", "ticker", "close", "volume"]].sort_values(["date", "ticker"]).reset_index(drop=True)

    last_date = pd.Timestamp(panel["date"].max())
    ended = sorted({t for t, g in long.groupby("ticker") if g["date"].max() < last_date - pd.Timedelta(days=30)} & members)
    report.update(
        {
            "start": panel["date"].min(),
            "end": panel["date"].max(),
            "top_n": top_n,
            "n_candidates": len(kept),
            "n_ever_members": len(members),
            "n_members_last_date": int(membership["end"].isna().sum()),
            "ended_before_last_date": ended,
            "rows": len(panel),
            "selection": "monthly top-N by trailing 30-day reported spot volume, ranked at the end of the previous month",
        }
    )
    return {"panel": panel, "membership": membership, "report": report}


def safe_float(x: object) -> float | None:
    try:
        v = float(x)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None
