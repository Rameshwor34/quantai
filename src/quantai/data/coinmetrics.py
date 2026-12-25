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
import re
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.manifest import sha256_file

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
    """Read complete daily source observations; never fabricate missing USD volume."""
    with open(path, encoding="utf-8") as fh:
        header = fh.readline().strip().split(",")
    if PRICE_COL not in header or VOLUME_COL not in header:
        return None
    if not re.fullmatch(r"[a-zA-Z0-9_+.-]+", path.stem):
        raise ValueError("invalid Coin Metrics asset identifier")
    df = pd.read_csv(path, usecols=["time", PRICE_COL, VOLUME_COL])
    df = df.rename(columns={"time": "date", PRICE_COL: "close", VOLUME_COL: "volume_usd"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["date"].isna().any() or df["date"].dt.tz is not None or (df["date"] != df["date"].dt.normalize()).any() or df["date"].duplicated().any():
        raise ValueError(f"{path.stem}: invalid or duplicate daily dates")
    for c in ("close", "volume_usd"):
        numeric = pd.to_numeric(df[c], errors="coerce")
        malformed = df[c].notna() & ~np.isfinite(numeric)
        if malformed.any():
            raise ValueError(f"{path.stem}: malformed {c}")
        df[c] = numeric
    if (df["close"] <= 0).any() or (df["volume_usd"] < 0).any():
        raise ValueError(f"{path.stem}: negative volume or nonpositive price")
    df = df.dropna(subset=["close", "volume_usd"]).sort_values("date").reset_index(drop=True)
    return None if df.empty else df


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
    # Never form a return across a missing day. Resolve ambiguous groups using only
    # the ranked, retained representative, not a chain of already rejected proxies.
    rets = {}
    for asset, prices in series.items():
        daily = prices.sort_index()
        gaps = daily.index.to_series().diff() == pd.Timedelta(days=1)
        rets[asset] = np.log(daily.astype(float)).diff().where(gaps)
    names = sorted(rets, key=lambda a: (-int(series[a].notna().sum()), a))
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
                dup.add(b)
    return dup


def monthly_selection(volume: pd.DataFrame, *, top_n: int, start: pd.Timestamp, end: pd.Timestamp,
                      lookback_days: int = 30, min_history_days: int = 60) -> pd.DataFrame:
    """Ex-ante monthly ranking using only fully observed prior windows and observed-history counts."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if start > end or any(pd.isna(d) or d.tz is not None or d != d.normalize() for d in (start, end)):
        raise ValueError("invalid monthly selection dates")
    if any(type(n) is not int or n < 1 for n in (top_n, lookback_days, min_history_days)):
        raise ValueError("positive integer ranking settings required")
    idx = volume.index
    if not isinstance(idx, pd.DatetimeIndex) or idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.equals(idx.normalize()):
        raise ValueError("volume observations need unique daily labels")
    if not volume.columns.is_unique or not all(isinstance(t, str) and t for t in volume.columns):
        raise ValueError("volume columns must identify unique tickers")
    vol = volume.sort_index()
    if np.isinf(vol.to_numpy(dtype=float)).any() or (vol < 0).any().any():
        raise ValueError("volume must be nonnegative finite or missing")
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    rows = []
    for m in months:
        rank_end = m - pd.Timedelta(days=1)
        dates = pd.date_range(rank_end - pd.Timedelta(days=lookback_days - 1), rank_end)
        window = vol.reindex(dates)
        history_counts = vol.loc[:rank_end].notna().sum()
        eligible = (window.notna().sum() == lookback_days) & (history_counts >= min_history_days)
        scores = window.loc[:, eligible].mean()
        ranking = sorted(((t, float(v)) for t, v in scores.items() if v > 0), key=lambda x: (-x[1], x[0]))
        for rank, (ticker, score) in enumerate(ranking[:top_n], 1):
            rows.append({"ticker": ticker, "start": max(m, start), "end": min(m + pd.offsets.MonthEnd(0), end),
                         "decision_date": rank_end, "score_usd": score, "rank": rank,
                         "history_observations": int(history_counts[ticker]), "lookback_observations": lookback_days})
    return pd.DataFrame(rows, columns=["ticker", "start", "end", "decision_date", "score_usd", "rank",
                                       "history_observations", "lookback_observations"])


def observed_membership(selection: pd.DataFrame, volume: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    """Retrospective observed availability intersected with scheduled selections; not a trading signal."""
    rows = []
    vol = volume.sort_index()
    for r in selection.itertuples(index=False):
        dates = vol.loc[r.start:r.end, r.ticker].dropna().index
        if dates.empty:
            continue
        segments = dates.to_series().diff().ne(pd.Timedelta(days=1)).cumsum()
        for _, segment in dates.to_series().groupby(segments.to_numpy()):
            rows.append((r.ticker, segment.iloc[0], segment.iloc[-1]))
    if not rows:
        return pd.DataFrame(columns=["ticker", "start", "end"])
    merged = []
    df = pd.DataFrame(rows, columns=["ticker", "start", "end"]).sort_values(["ticker", "start"])
    for t, g in df.groupby("ticker", sort=True):
        cur_s, cur_e = None, None
        for r in g.itertuples(index=False):
            if cur_s is None:
                cur_s, cur_e = r.start, r.end
            elif r.start <= cur_e + pd.Timedelta(days=1):
                cur_e = max(cur_e, r.end)
            else:
                merged.append({"ticker": t, "start": cur_s, "end": cur_e})
                cur_s, cur_e = r.start, r.end
        merged.append({"ticker": t, "start": cur_s, "end": cur_e})
    out = pd.DataFrame(merged)
    out["start"] = out["start"].dt.date.astype(str)
    out["end"] = [None if e >= end else e.date().isoformat() for e in out["end"]]
    return out


def monthly_top_n_membership(
    volume: pd.DataFrame, *, top_n: int, start: pd.Timestamp, end: pd.Timestamp, lookback_days: int = 30,
    min_history_days: int = 60,
) -> pd.DataFrame:
    """Compatibility observed membership; use monthly_selection for ex-ante planned decisions."""
    selection = monthly_selection(volume, top_n=top_n, start=start, end=end, lookback_days=lookback_days,
                                  min_history_days=min_history_days)
    return observed_membership(selection, volume, end)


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
    fingerprints = {}
    for f in files:
        if f.stem.lower() in fingerprints:
            raise ValueError("ambiguous case-insensitive source identifier")
        before = sha256_file(f)
        df = read_asset(f)
        if sha256_file(f) != before:
            raise ValueError(f"source changed during read: {f.name}")
        fingerprints[f.stem.lower()] = {"path": f.name, "sha256": before, "bytes": f.stat().st_size,
                                        "usable_rows": 0 if df is None else len(df)}
        if df is not None:
            raw[f.stem] = df
    if not raw:
        raise ValueError("no source assets with complete prices and reported volumes")
    t0 = pd.Timestamp(start)
    t1 = pd.Timestamp(end) if end else max(df["date"].max() for df in raw.values())
    cutoff = t0 - pd.Timedelta(days=1)
    report: dict = {"files_with_price_and_volume": len(raw), "classification_cutoff": cutoff.date().isoformat(), "requested_end": t1.date().isoformat(),
                    "classification_basis": "fixed pre-study observed history; post-cutoff new assets are not classified by future prices"}

    # Prefer the canonical base-file identity, otherwise choose the lexicographically first
    # chain ID. This is a stable identifier rule, not a choice based on full-sample longevity.
    by_base: dict[str, str] = {}
    for a in sorted(raw):
        b = _base_name(a)
        if b not in by_base or (a == b and by_base[b] != b):
            by_base[b] = a
    if len({b.upper() for b in by_base}) != len(by_base):
        raise ValueError("base asset identifiers collide after normalization")
    report["multichain_copies_dropped"] = sorted(set(raw) - set(by_base.values()))
    kept = {b: raw[a] for b, a in by_base.items()}

    # Stable/duplicate rules apply strictly to observations available before the study starts.
    # Future entrants are intentionally not retrospectively reclassified.
    frozen = {b: df[df["date"] <= cutoff] for b, df in kept.items()}
    report["assets_without_classification_history"] = sorted(b for b, df in frozen.items() if len(df) < 30)
    stables = sorted(b for b, df in frozen.items() if is_stablecoin(df["close"]))
    report["stablecoins_dropped"] = stables
    for b in stables:
        kept.pop(b)
    closes = {b: frozen[b].set_index("date")["close"] for b in kept if not frozen[b].empty}
    dups = sorted(find_duplicates(closes))
    report["duplicates_dropped"] = dups
    for b in dups:
        kept.pop(b)
    if not kept:
        raise ValueError("all source assets excluded by pre-study classification")
    long = pd.concat([df.assign(ticker=b.upper(), source_asset=by_base[b]) for b, df in kept.items()], ignore_index=True)
    # Keep all earlier data for the observed-history count; rank windows use explicit dates.
    long = long[long["date"] <= t1]
    volume_wide = long.pivot(index="date", columns="ticker", values="volume_usd")
    selection = monthly_selection(volume_wide, top_n=top_n, start=t0, end=t1)
    membership = observed_membership(selection, volume_wide, t1)
    members = set(membership["ticker"])
    if not members:
        raise ValueError("no observed crypto member records under strict ranking coverage")
    panel = long[long["ticker"].isin(members) & (long["date"] >= t0)].copy()
    panel["volume"] = panel["volume_usd"] / panel["close"]
    panel["date"] = panel["date"].dt.date.astype(str)
    panel = panel.sort_values(["date", "ticker"]).reset_index(drop=True)
    lineage = panel[["date", "ticker", "source_asset", "volume_usd", "close", "volume"]].copy()
    lineage["source_sha256"] = lineage["source_asset"].map(lambda a: fingerprints[a.lower()]["sha256"])
    panel = panel[["date", "ticker", "close", "volume"]]
    scheduled = int(sum((r.end - r.start).days + 1 for r in selection.itertuples(index=False)))
    observed = int(sum((min(pd.Timestamp(r.end) if pd.notna(r.end) else t1, t1) - pd.Timestamp(r.start)).days + 1
                       for r in membership.itertuples(index=False)))
    report["scheduled_member_days"] = scheduled
    report["observed_member_days"] = observed
    report["missing_scheduled_member_days"] = scheduled - observed
    report["eligibility_note"] = "selection is ex-ante; observed membership intersects actual bars and is retrospective, not a delisting timestamp"
    report["calendar"] = "UTC daily source labels; provider publication and historical revision latency unverified"
    report["input_fingerprints"] = fingerprints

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
            "delisting_status_verified": False,
            "rows": len(panel),
            "selection": "monthly top-N by complete trailing 30-day reported spot volume, ranked at the end of previous month; ticker-ascending tie break",
        }
    )
    return {"panel": panel, "membership": membership, "selection": selection, "lineage": lineage, "report": report}


def safe_float(x: object) -> float | None:
    try:
        v = float(x)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None
