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
from quantai.data.audit import membership_check, schema_check  # noqa: E402
from quantai.data.equities import (  # noqa: E402
    EXCLUDED,
    RENAMES,
    SYMBOL_PERIODS,
    choose_series,
    panel_coverage,
    read_kaggle_us_stock,
    spans_by_ticker,
    splice_periods,
)
from quantai.data.equity_provenance import (  # noqa: E402
    lineage_digest,
    membership_window,
    selected_lineage,
    source_fingerprints,
    validate_lineage,
    verify_source_fingerprints,
    yahoo_adjusted_frame,
)
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, sha256_file  # noqa: E402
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
        if df.empty:
            return None
        df["date"] = pd.to_datetime(df["date"])
        if not df["date"].between(pd.Timestamp(start), pd.Timestamp(end)).all():
            raise RuntimeError(f"{symbol}: cache contains observations outside requested window")
        checked = schema_check(df.assign(ticker=symbol))
        if not checked["passed"]:
            raise RuntimeError(f"{symbol}: malformed cached bars: {checked['issues']}")
        return df.sort_values("date").reset_index(drop=True)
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
        try:
            df = yahoo_adjusted_frame(res, start, end)
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f"{symbol}: invalid adjusted-bar response ({exc})") from exc
        df.to_parquet(key, index=False)
        return df if len(df) else None
    raise RuntimeError(f"{symbol}: {last}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2016, 1, 1))
    ap.add_argument("--end", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(days=2),
                    help="last date (default: two days ago, so no partial bar enters)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--membership-known-through", type=dt.date.fromisoformat,
                    help="Explicitly attest snapshot history is complete through this date; default last effective snapshot")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    history = read_history(HISTORY)
    window = membership_window(history, args.start, args.end, args.membership_known_through)
    cands = sorted(historical_members(history, args.start, args.end))
    current = members_on(history, args.end)
    kaggle = next(iter(sorted((DATA_DIR / "raw" / "kaggle" / "us_stocks_prices").glob("*/Stocks"))), None)
    print(f"[real] {len(cands)} index members {args.start}..{args.end}, {len(set(cands) - current)} have left; "
          f"second vendor: {'yes' if kaggle else 'MISSING (python scripts/download_kaggle_anon.py)'}", flush=True)

    symbols = {t: RENAMES.get(t, t).replace(".", "-") for t in cands}
    wanted = set(symbols.values()) | {s for t in cands for *_, s in SYMBOL_PERIODS.get(t, []) if s}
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

    members = membership_intervals(history, tickers=set(cands), end=args.end)
    members = members[members["end"].isna() | (members["end"] >= args.start.isoformat())]
    members = members[members["start"] <= args.end.isoformat()].reset_index(drop=True)
    spans = spans_by_ticker(members)

    frames, decisions, conflicts = [], [], []
    source_files = {"membership_history": HISTORY}
    for sym in sorted(wanted):
        key = CACHE / f"{sym}_{args.start}_{args.end}.parquet"
        if not key.is_file():
            raise RuntimeError(f"missing source snapshot for {sym}")
        source_files[f"yahoo:{sym}"] = key
    for t in cands:
        if t in EXCLUDED:
            decisions.append({"ticker": t, "symbol": symbols[t], "source": None, "reason": f"excluded: {EXCLUDED[t]}",
                              "corr": None, "overlap": 0})
            continue
        y = splice_periods(t, prices) if t in SYMBOL_PERIODS else prices[symbols[t]]
        if kaggle:
            archive_file = kaggle / f"{t.lower().replace('.', '-')}.us.txt"
            if archive_file.is_file():
                source_files[f"kaggle:{t.lower().replace('.', '-')}"] = archive_file
        k = read_kaggle_us_stock(kaggle, t) if kaggle else None
        k = k[k["date"].between(pd.Timestamp(args.start), pd.Timestamp(args.end))] if k is not None else None
        c = choose_series(
            None if y is None else y.set_index("date")["close"],
            None if k is None else k.set_index("date")["close"], spans[t])
        decisions.append({"ticker": t, "symbol": symbols[t], "source": c.source, "reason": c.reason,
                          "corr": None if c.corr is None else round(c.corr, 4), "overlap": c.overlap})
        pick, events = selected_lineage(t, symbols[t], y, k, c, spans[t])
        if pick is not None:
            frames.append(pick)
            conflicts.extend(events)
    if not frames:
        raise RuntimeError("no usable equity observations")
    provenance = pd.concat(frames, ignore_index=True)
    # Explicitly label this coverage calendar as cross-sectional, not exchange-certified.
    per_day = provenance.groupby("date")["ticker"].size()
    kept = per_day[per_day > 0.5 * per_day.median()].index
    dropped = sorted(d.date().isoformat() for d in per_day.index.difference(kept))
    provenance = provenance[provenance["date"].isin(kept)].sort_values(["date", "ticker"]).reset_index(drop=True)
    panel = provenance[["date", "ticker", "close", "volume"]].copy()
    quality = schema_check(panel)
    if not quality["passed"]:
        raise ValueError(f"invalid canonical panel: {quality['issues']}")
    lineage = validate_lineage(panel, provenance)
    conflicts = [c for c in conflicts if c["date"] not in dropped]
    sources = source_fingerprints(source_files, DATA_DIR)
    missing_sources = set(provenance["source_id"]) - set(sources)
    if missing_sources:
        raise ValueError(f"unresolved selected source IDs: {sorted(missing_sources)}")
    if issues := verify_source_fingerprints(sources, DATA_DIR):
        raise RuntimeError(f"source snapshots changed after fingerprint capture: {issues}")
    calendar = pd.DatetimeIndex(sorted(panel["date"].unique()))
    cov = panel_coverage({t: pd.DatetimeIndex(g) for t, g in panel.groupby("ticker")["date"]}, spans, calendar)

    out_panel = panel.assign(date=panel["date"].dt.strftime("%Y-%m-%d"))
    priced = set(panel["ticker"])
    mem_out = members[members["ticker"].isin(priced)].reset_index(drop=True)
    membership_quality = membership_check(mem_out, panel)
    if not membership_quality["passed"]:
        raise ValueError(f"invalid canonical membership: {membership_quality['issues']}")
    out_panel.to_parquet(OUT / "equities_panel.parquet", index=False)
    mem_out.to_parquet(OUT / "equities_membership.parquet", index=False)
    out_provenance = provenance.assign(date=provenance["date"].dt.strftime("%Y-%m-%d"))
    out_provenance.to_parquet(OUT / "equities_provenance.parquet", index=False)
    lineage_report = {"schema_version": 1, "window": window, "inputs": sources, "lineage": lineage,
                      "calendar": {"basis": "observed cross-section, not official exchange calendar", "dropped_sessions": dropped},
                      "output_sha256": {name: sha256_file(OUT / name) for name in (
                          "equities_panel.parquet", "equities_membership.parquet", "equities_provenance.parquet")},
                      "assumption": "identity seams and unresolved cross-vendor conflicts are zero-return sensitivity assumptions, not observed returns"}
    lineage_report["metadata_sha256"] = lineage_digest(lineage_report)
    (OUT / "equities_provenance.json").write_text(json.dumps(lineage_report, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")

    d = pd.DataFrame(decisions)
    checked = d[(d["overlap"] >= 60) & d["corr"].notna()]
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
        "coverage_by_year": cov, "membership_window": window, "lineage": lineage,
        "calendar_basis": "observed cross-section, not official exchange calendar",
        "dropped_sessions": dropped, "provenance_metadata_sha256": lineage_report["metadata_sha256"],
        "note": "coverage_pct = share of (index member, trading day) slots with a price on that day. The rest is the "
        "panel's remaining survivorship bias: names acquired or delisted after November 2017 that no free source serves.",
    }
    rep_dir = ARTIFACTS_DIR / "real"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "equities_coverage.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    d.to_csv(rep_dir / "equities_sources.csv", index=False)

    manifest = load_manifest(DATA_DIR / "manifest.yaml")
    span = {"start": args.start.isoformat(), "end": report["end"]}
    register_dataset(
        manifest, "real_equities_panel_v2",
        source="Yahoo Finance chart API; Kaggle borismarjanovic/price-volume-data-for-all-us-stocks-etfs for names Yahoo dropped",
        licence="Vendor terms, local research use only; rows never republished",
        path="raw/real/equities_panel.parquet", rows=len(panel), base_dir=DATA_DIR,
        coverage={**span, "n_assets": len(priced), "min_year_pct": min(c["coverage_pct"] for c in cov)},
        notes="All index members since start, not today's list. Adjusted closes. Supersedes real_equities_panel_v1.")
    register_dataset(
        manifest, "real_equities_membership_v2", source="GitHub fja05680/sp500 (historical components)",
        licence="MIT (repository)", path="raw/real/equities_membership.parquet", rows=len(mem_out), base_dir=DATA_DIR,
        coverage={**span, "n_assets": len(priced)}, notes="Index membership intervals; a ticker can have several.")
    for name, filename, count in (
        ("real_equities_provenance_v1", "equities_provenance.parquet", len(out_provenance)),
        ("real_equities_provenance_metadata_v1", "equities_provenance.json", None),
    ):
        register_dataset(manifest, name, source="Derived from local Yahoo/Kaggle and membership source snapshots",
                         licence="Vendor terms, local research use only; rows never republished",
                         path=f"raw/real/{filename}", rows=count, base_dir=DATA_DIR, coverage={**span, "n_assets": len(priced)},
                         notes="Local data lineage, not independent authenticity; includes unverified source basis and assumed returns.")
    for old in ("real_equities_panel_v1", "real_equities_membership_v1"):
        manifest["datasets"].pop(old, None)
    save_manifest(manifest, DATA_DIR / "manifest.yaml")

    print(f"[real] panel: {len(panel)} rows, {len(priced)}/{len(cands)} tickers {report['by_source']}; "
          f"rejected reused symbols: {report['reused_symbols_rejected']}; "
          f"{len(conflicts)} contradictory vendor days neutralised", flush=True)
    print("[real] coverage: " + ", ".join(f"{c['year']} {c['coverage_pct']}%" for c in cov), flush=True)
    print(f"[real] missing: {' '.join(report['missing_tickers'])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
