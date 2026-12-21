"""Build real-data panels for the campaign's --data real path.

Equities: point-in-time S&P 500 membership from data/open/sp500_history_fja05680.csv
          plus daily prices from Yahoo Finance. Candidates are EVERY ticker that was a member at any
          time in the window (not today's members), so names that later left the index stay in.
          Yahoo has no prices for many delisted tickers; the per-year coverage of the members that do
          have prices is written to artifacts/real/equities_coverage.json and must be reported.
Crypto:   daily prices for a fixed list of today's liquid pairs from Yahoo Finance. This list is
          survivors-only by construction; prefer the Coin Metrics point-in-time panel
          (scripts/build_coinmetrics_panels.py, data/raw/real_cm).

Output (data/raw/real/):
  equities_panel.parquet        long: date,ticker,close,volume
  equities_membership.parquet   ticker,start,end (end empty = still listed)
  crypto_panel.parquet
  crypto_membership.parquet

Usage:  python scripts/build_real_panels.py [--max-equities N] [--start 2016-01-01]   (default: all candidates)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import pandas as pd
import polars as pl
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW = DATA_DIR / "raw"
OUT = RAW / "real"
OPEN = DATA_DIR / "open"
FJA = OPEN / "sp500_history_fja05680.csv"

sys.path.insert(0, str(ROOT / "src"))

from quantai.data.sp500 import (  # noqa: E402
    choose_candidates,
    coverage_by_year,
    historical_members,
    members_on,
    membership_intervals,
    read_history,
)

CRYPTO_TICKERS = [
    "BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD", "XRP-USD", "ADA-USD", "DOGE-USD",
    "AVAX-USD", "DOT-USD", "MATIC-USD", "LINK-USD", "LTC-USD", "BCH-USD", "UNI-USD",
    "ATOM-USD", "XLM-USD", "ETC-USD", "FIL-USD", "APT-USD", "ARB-USD", "OP-USD",
    "NEAR-USD", "AAVE-USD", "MKR-USD", "GRT-USD", "ALGO-USD", "VET-USD", "ICP-USD",
    "HBAR-USD", "QNT-USD",
]


def yahoo_daily(ticker: str, start: dt.date, end: dt.date, retries: int = 3) -> pd.DataFrame | None:
    p1 = int(dt.datetime(start.year, start.month, start.day, tzinfo=dt.UTC).timestamp())
    p2 = int(dt.datetime(end.year, end.month, end.day, tzinfo=dt.UTC).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1={p1}&period2={p2}&interval=1d&events=history"
    for _ in range(retries):
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            if r.status_code != 200:
                time.sleep(1.0)
                continue
            d = r.json()
            res = (d.get("chart", {}).get("result") or [None])[0]
            if not res or "timestamp" not in res:
                return None
            ts = res["timestamp"]
            q = res["indicators"]["quote"][0]
            adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose")
            close = adj if adj is not None else q.get("close")
            rows = []
            for i, t in enumerate(ts):
                c = close[i] if close else None
                v = q["volume"][i] if q.get("volume") else None
                if c is None:
                    continue
                rows.append((dt.datetime.utcfromtimestamp(t).date().isoformat(), float(c), float(v or 0.0)))
            if not rows:
                return None
            df = pd.DataFrame(rows, columns=["date", "close", "volume"])
            df["ticker"] = ticker
            return df[["date", "ticker", "close", "volume"]]
        except Exception:  # noqa: BLE001
            time.sleep(1.0)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-equities", type=int, default=None, help="seeded random subset (default: all candidates)")
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--end", default="2026-12-31")
    args = ap.parse_args()

    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    OUT.mkdir(parents=True, exist_ok=True)

    # ---- Equities ----
    print("[real] reading S&P 500 history ...", flush=True)
    history = read_history(FJA)
    candidates = historical_members(history, start, end)
    current = set(members_on(history, end))
    selected = choose_candidates(candidates, args.max_equities)
    print(
        f"[real] {len(candidates)} tickers were S&P 500 members between {start} and {end} "
        f"({len(candidates - current)} have since left); downloading {len(selected)}",
        flush=True,
    )

    eq_frames = []
    for i, t in enumerate(selected, 1):
        df = yahoo_daily(t.replace(".", "-"), start, end)
        if df is not None and len(df) > 50:
            df["ticker"] = t
            eq_frames.append(df)
        if i % 25 == 0 or i == len(selected):
            print(f"[real] equities {i}/{len(selected)} ok={len(eq_frames)}", flush=True)
        time.sleep(0.15)
    if not eq_frames:
        raise SystemExit("no equity data downloaded")
    eq_panel = pd.concat(eq_frames, ignore_index=True)
    eq_panel = eq_panel.sort_values(["date", "ticker"]).reset_index(drop=True)
    pl.from_pandas(eq_panel).write_parquet(OUT / "equities_panel.parquet")
    priced = set(eq_panel["ticker"].unique())
    print(f"[real] equities panel: {len(eq_panel)} rows, {len(priced)} tickers", flush=True)

    eq_mem = membership_intervals(history, tickers=priced)
    pl.from_pandas(eq_mem).write_parquet(OUT / "equities_membership.parquet")
    cov = coverage_by_year(history, priced, range(start.year, end.year + 1))
    report = {
        "candidates": len(candidates),
        "left_index_since_start": len(candidates - current),
        "downloaded": len(selected),
        "priced": len(priced),
        "priced_that_left_index": len(priced - current),
        "coverage_by_year": cov,
        "note": "Members on 2 January of each year with price data. Missing names are mostly delisted tickers "
        "the price source no longer serves: the remaining survivorship bias of this panel.",
    }
    rep_dir = ROOT / "artifacts" / "real"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "equities_coverage.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"[real] equities membership: {len(eq_mem)} intervals; coverage by year: "
          + ", ".join(f"{c['year']}: {c['coverage_pct']}%" for c in cov), flush=True)

    # ---- Crypto ----
    cr_frames = []
    for i, t in enumerate(CRYPTO_TICKERS, 1):
        df = yahoo_daily(t, dt.date(2019, 1, 1), end)
        if df is not None and len(df) > 50:
            cr_frames.append(df)
        print(f"[real] crypto {i}/{len(CRYPTO_TICKERS)} {t} ok={df is not None and len(df) > 50}", flush=True)
        time.sleep(0.15)
    if not cr_frames:
        raise SystemExit("no crypto data downloaded")
    cr_panel = pd.concat(cr_frames, ignore_index=True)
    cr_panel = cr_panel.sort_values(["date", "ticker"]).reset_index(drop=True)
    pl.from_pandas(cr_panel).write_parquet(OUT / "crypto_panel.parquet")
    print(f"[real] crypto panel: {len(cr_panel)} rows, {cr_panel['ticker'].nunique()} pairs", flush=True)

    # membership: start = first date with data, end = None
    cr_mem_rows = []
    for t in cr_panel["ticker"].unique():
        sub = cr_panel[cr_panel["ticker"] == t]
        cr_mem_rows.append({"ticker": t, "start": sub["date"].min(), "end": None})
    cr_mem = pd.DataFrame(cr_mem_rows, columns=["ticker", "start", "end"])
    pl.from_pandas(cr_mem).write_parquet(OUT / "crypto_membership.parquet")
    print(f"[real] crypto membership: {len(cr_mem)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
