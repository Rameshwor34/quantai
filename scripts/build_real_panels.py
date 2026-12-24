"""Build the real point-in-time S&P 500 panel for ``run_campaign.py --data real --markets equities``.

Candidates are EVERY ticker that was an index member at any time in the window, not today's list.
Prices: Yahoo Finance daily adjusted closes (primary), with the Kaggle US stock archive (adjusted, to
Nov 2017) filling names Yahoo no longer serves and cross-checking company identity where both exist.
Renames and reused symbols are handled in ``quantai.data.equities``. What is still missing is measured
per year and written to artifacts/real/equities_coverage.json: it is the panel's remaining
survivorship bias and must be reported next to every result.

Crypto uses the Coin Metrics point-in-time panel (scripts/build_coinmetrics_panels.py) instead.

Output (git-ignored): data/raw/real/equities_panel.parquet       date,ticker,close,volume
                      data/raw/real/equities_membership.parquet  ticker,start,end (end empty = member)
Downloads are cached per symbol in data/raw/yahoo_cache/, so an interrupted run resumes.

Usage:  python scripts/build_real_panels.py [--start 2016-01-01] [--end YYYY-MM-DD] [--workers 4]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.data.equities import (  # noqa: E402
    EXCLUDED,
    RENAMES,
    SYMBOL_PERIODS,
    choose_series,
    neutralise_conflicts,
    panel_coverage,
    read_kaggle_us_stock,
    spans_by_ticker,
    splice_periods,
)
from quantai.data.manifest import load_manifest, register_dataset, save_manifest  # noqa: E402
from quantai.data.sp500 import historical_members, members_on, membership_intervals, read_history  # noqa: E402

OUT = DATA_DIR / "raw" / "real"
CACHE = DATA_DIR / "raw" / "yahoo_cache"
HISTORY = DATA_DIR / "open" / "sp500_history_fja05680.csv"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"


def yahoo_daily(symbol: str, start: dt.date, end: dt.date, retries: int = 4) -> pd.DataFrame | None:
    """Daily adjusted close and volume; None when Yahoo has no such symbol. Cached per symbol and window."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / f"{symbol}_{start}_{end}.parquet"
    if key.exists():
        df = pd.read_parquet(key)
        return df if len(df) else None
    params = {
        "period1": int(dt.datetime.combine(start, dt.time(), dt.UTC).timestamp()),
        "period2": int(dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), dt.UTC).timestamp()),
        "interval": "1d",
        "events": "history",
    }
    last = "no response"
    for attempt in range(retries):
        try:
            r = requests.get(YAHOO.format(sym=symbol), params=params, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        except requests.RequestException as exc:
            last = str(exc)[:80]
            time.sleep(2.0 * (attempt + 1))
            continue
        res = ((r.json().get("chart") or {}).get("result") or [None])[0] if r.status_code == 200 else None
        if r.status_code in (400, 404) or (r.status_code == 200 and (not res or "timestamp" not in res)):
            pd.DataFrame(columns=["date", "close", "volume"]).to_parquet(key, index=False)  # known absent
            return None
        if r.status_code != 200:  # rate limited or server error: back off, never record as absent
            last = f"HTTP {r.status_code}"
            time.sleep(5.0 * (attempt + 1))
            continue
        quote = res["indicators"]["quote"][0]
        adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or quote["close"]
        day = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(res["meta"]["exchangeTimezoneName"])
        df = pd.DataFrame({"date": day.tz_localize(None).normalize(), "close": adj, "volume": quote["volume"]})
        df = df.dropna(subset=["close"])
        df = df[(df["close"] > 0) & (df["date"] <= pd.Timestamp(end))].drop_duplicates("date", keep="last")
        df["volume"] = df["volume"].fillna(0.0).astype(float)
        df.to_parquet(key, index=False)
        return df if len(df) else None
    raise RuntimeError(f"{symbol}: {last}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2016, 1, 1))
    ap.add_argument("--end", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(days=2),
                    help="last date (default: two days ago, so no partial bar enters)")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    history = read_history(HISTORY)
    cands = sorted(historical_members(history, args.start, args.end))
    current = members_on(history, args.end)
    kaggle = next(iter(sorted((DATA_DIR / "raw" / "kaggle" / "us_stocks_prices").glob("*/Stocks"))), None)
    print(f"[real] {len(cands)} index members {args.start}..{args.end}, {len(set(cands) - current)} have left; "
          f"second vendor: {'yes' if kaggle else 'MISSING (python scripts/download_kaggle_anon.py)'}", flush=True)

    symbols = {t: RENAMES.get(t, t).replace(".", "-") for t in cands}
    wanted = set(symbols.values()) | {s for ps in SYMBOL_PERIODS.values() for *_, s in ps if s}
    failed: dict[str, str] = {}

    def fetch(sym: str) -> tuple[str, pd.DataFrame | None]:
        try:
            return sym, yahoo_daily(sym, args.start, args.end)
        except RuntimeError as exc:
            failed[sym] = str(exc)
            return sym, None

    prices: dict[str, pd.DataFrame | None] = {}
    with ThreadPoolExecutor(args.workers) as pool:
        for i, (sym, df) in enumerate(pool.map(fetch, sorted(wanted)), 1):
            prices[sym] = df
            if i % 100 == 0:
                print(f"[real] yahoo {i} symbols, {sum(v is not None for v in prices.values())} with data", flush=True)
    if failed:
        # A transient failure must not masquerade as a delisting. The cache makes a re-run cheap.
        raise SystemExit(f"[real] {len(failed)} symbols failed after retries, re-run to resume: {list(failed.items())[:5]}")

    members = membership_intervals(history, tickers=set(cands))
    members = members[members["end"].isna() | (members["end"] >= args.start.isoformat())]
    members = members[members["start"] <= args.end.isoformat()].reset_index(drop=True)
    spans = spans_by_ticker(members)

    frames, decisions, conflicts = [], [], []
    for t in cands:
        if t in EXCLUDED:
            decisions.append({"ticker": t, "symbol": symbols[t], "source": None, "reason": f"excluded: {EXCLUDED[t]}",
                              "corr": None, "overlap": 0})
            continue
        y = splice_periods(t, prices) if t in SYMBOL_PERIODS else prices[symbols[t]]
        k = read_kaggle_us_stock(kaggle, t) if kaggle else None
        k = k[k["date"] >= pd.Timestamp(args.start)] if k is not None else None
        c = choose_series(
            None if y is None else y.set_index("date")["close"],
            None if k is None else k.set_index("date")["close"], spans[t])
        decisions.append({"ticker": t, "symbol": symbols[t], "source": c.source, "reason": c.reason,
                          "corr": None if c.corr is None else round(c.corr, 4), "overlap": c.overlap})
        pick = {"primary": y, "secondary": k}.get(c.source)
        if pick is not None:
            other = k if c.source == "primary" else None
            if other is not None and c.overlap >= 60:
                fixed, bad = neutralise_conflicts(pick.set_index("date")["close"], other.set_index("date")["close"])
                pick = pick.assign(close=fixed.to_numpy())
                conflicts += [{"ticker": t, **b} for b in bad]
            frames.append(pick.assign(ticker=t)[["date", "ticker", "close", "volume"]])
    panel = pd.concat(frames, ignore_index=True)
    # Keep the exchange calendar: dates on which a real cross-section traded.
    per_day = panel.groupby("date")["ticker"].size()
    panel = panel[panel["date"].isin(per_day[per_day > 0.5 * per_day.median()].index)]
    panel = panel.sort_values(["date", "ticker"]).reset_index(drop=True)
    calendar = pd.DatetimeIndex(sorted(panel["date"].unique()))
    cov = panel_coverage({t: pd.DatetimeIndex(g) for t, g in panel.groupby("ticker")["date"]}, spans, calendar)

    out_panel = panel.assign(date=panel["date"].dt.strftime("%Y-%m-%d"))
    out_panel.to_parquet(OUT / "equities_panel.parquet", index=False)
    priced = set(panel["ticker"])
    mem_out = members[members["ticker"].isin(priced)].reset_index(drop=True)
    mem_out.to_parquet(OUT / "equities_membership.parquet", index=False)

    d = pd.DataFrame(decisions)
    checked = d[d["overlap"] >= 60]
    report = {
        "start": args.start.isoformat(), "end": calendar[-1].date().isoformat(), "trading_days": len(calendar),
        "candidates": len(cands), "left_index": len(set(cands) - current), "priced": len(priced),
        "priced_that_left_index": len(priced - current),
        "by_source": {"yahoo": int((d["source"] == "primary").sum()), "kaggle": int((d["source"] == "secondary").sum()),
                      "missing": int(d["source"].isna().sum())},
        "renamed_symbols_used": int(((d["ticker"].isin(RENAMES)) & (d["source"] == "primary")).sum()),
        "reused_symbols_rejected": d.loc[d["reason"].str.contains("different company|disagree"), "ticker"].tolist(),
        "identity_checked": len(checked), "identity_median_corr": round(float(checked["corr"].median()), 5) if len(checked) else None,
        "conflict_days_neutralised": conflicts,
        "excluded": EXCLUDED,
        "missing_tickers": d.loc[d["source"].isna(), "ticker"].tolist(),
        "coverage_by_year": cov,
        "note": "coverage_pct = share of (index member, trading day) slots with a price on that day. The rest is the "
        "panel's remaining survivorship bias: names acquired or delisted after November 2017 that no free source serves.",
    }
    rep_dir = ARTIFACTS_DIR / "real"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "equities_coverage.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    d.to_csv(rep_dir / "equities_sources.csv", index=False)

    manifest = load_manifest()
    span = {"start": args.start.isoformat(), "end": report["end"]}
    register_dataset(
        manifest, "real_equities_panel_v2",
        source="Yahoo Finance chart API; Kaggle borismarjanovic/price-volume-data-for-all-us-stocks-etfs for names Yahoo dropped",
        licence="Vendor terms, local research use only; rows never republished",
        path="raw/real/equities_panel.parquet", rows=len(panel),
        coverage={**span, "n_assets": len(priced), "min_year_pct": min(c["coverage_pct"] for c in cov)},
        notes="All index members since start, not today's list. Adjusted closes. Supersedes real_equities_panel_v1.")
    register_dataset(
        manifest, "real_equities_membership_v2", source="GitHub fja05680/sp500 (historical components)",
        licence="MIT (repository)", path="raw/real/equities_membership.parquet", rows=len(mem_out),
        coverage={**span, "n_assets": len(priced)}, notes="Index membership intervals; a ticker can have several.")
    for old in ("real_equities_panel_v1", "real_equities_membership_v1"):
        manifest["datasets"].pop(old, None)
    save_manifest(manifest)

    print(f"[real] panel: {len(panel)} rows, {len(priced)}/{len(cands)} tickers {report['by_source']}; "
          f"rejected reused symbols: {report['reused_symbols_rejected']}; "
          f"{len(conflicts)} contradictory vendor days neutralised", flush=True)
    print("[real] coverage: " + ", ".join(f"{c['year']} {c['coverage_pct']}%" for c in cov), flush=True)
    print(f"[real] missing: {' '.join(report['missing_tickers'])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
