"""Check that every real dataset is genuine by comparing it with an independent source.

Reads public files only: no account, no key, no order interface. Downloads are cached in data/verify/ (git-ignored).
Only aggregate agreement numbers are written, to reports/data_authenticity.json.

Usage:  python scripts/verify_data.py [--offline]     (exit code 1 when any check misses its threshold)
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import DATA_DIR  # noqa: E402
from quantai.data.authenticity import (  # noqa: E402
    check,
    checksum_ok,
    compare_returns,
    parse_wikipedia_members,
    register_new,
    set_overlap,
)
from quantai.data.equities import RENAMES  # noqa: E402
from quantai.data.manifest import load_manifest, save_manifest, verify_manifest  # noqa: E402
from quantai.data.sp500 import members_on, membership_intervals, read_history  # noqa: E402

CACHE = DATA_DIR / "verify"
KAGGLE = DATA_DIR / "raw" / "kaggle"
FRESH: set[str] = set()  # files downloaded in this run
OUT = ROOT / "reports" / "data_authenticity.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (research data check)"}
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500"
WIKI = "https://en.wikipedia.org/w/index.php?title=List_of_S%26P_500_companies&action=raw"
BINANCE = "https://data.binance.vision/"
BINANCE_LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix="

# Fixed before the first run. A check that misses its threshold is published as a failure.
MIN_CORR, MIN_SHARE, MIN_MEMBERS, EXACT = 0.95, 0.90, 0.95, 0.9999
# Findings from looking up every mismatch by hand on 24 December 2026.
SPY_NOTE = ("The largest miss, 2016, was looked up by hand: the fund file labels past companies with a later owner's symbol (Monsanto as BAYRY, Tiffany as LVMUY). "
            "For the 2016 file, 25 of the 26 unmatched rows were looked up and all 25 companies are in our history at that date, so the history was kept unchanged.")
IEX_NOTE = "Leaving out the three worst days lifts every one of them above 0.95. Those days are mostly bad prices in the IEX file, such as 2017-09-14, and splits or spin-offs it does not adjust for."

# Weber et al. (2019), "Anti-Money Laundering in Bitcoin", arXiv:1908.02591
ELLIPTIC = {"transactions": 203_769, "payments": 234_355, "time steps": 49, "illicit": 4_545, "licit": 42_019}


def fetch(url: str, name: str, offline: bool) -> bytes:
    path = CACHE / name
    if not path.exists():
        if offline:
            raise FileNotFoundError(f"{name} is not cached")
        r = requests.get(url, headers=HEADERS, timeout=60)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
        FRESH.add(f"verify/{name}")
    return path.read_bytes()


def binance_month(pair: str, month: str) -> tuple[pd.Series | None, bool]:
    """Daily closes of one month, used only when the publisher's checksum matches."""
    url = f"{BINANCE}data/spot/monthly/klines/{pair}/1d/{pair}-1d-{month}.zip"
    data = requests.get(url, headers=HEADERS, timeout=60)
    line = requests.get(url + ".CHECKSUM", headers=HEADERS, timeout=60)
    if not (data.ok and line.ok and checksum_ok(data.content, line.text)):
        return None, False
    with zipfile.ZipFile(io.BytesIO(data.content)) as z:
        df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 4], dtype=str)
    df = df[df[0].str.isdigit()]
    ts = df[0].astype("int64")
    ts = ts.where(ts < 10**14, ts // 1000)  # microseconds since 2025
    return pd.Series(df[4].astype(float).to_numpy(), index=pd.to_datetime(ts, unit="ms").dt.normalize()), True


def binance_months(pair: str) -> list[str]:
    r = requests.get(f"{BINANCE_LIST}data/spot/monthly/klines/{pair}/1d/", headers=HEADERS, timeout=60)
    r.raise_for_status()
    return sorted(set(re.findall(rf"{pair}-1d-(\d{{4}}-\d{{2}})\.zip<", r.text)))


def binance_sample(panel: pd.DataFrame, offline: bool) -> pd.DataFrame:
    """One month per quarter for each coin, against USDT, or BTC when there is no USDT pair."""
    path = CACHE / "binance_sample.parquet"
    if path.exists():
        return pd.read_parquet(path)
    if offline:
        raise FileNotFoundError("binance_sample.parquet is not cached")
    span = panel.groupby("ticker")["date"].agg(["min", "max"])
    with ThreadPoolExecutor(16) as pool:
        usdt = dict(zip(span.index, pool.map(lambda t: binance_months(f"{t}USDT"), span.index), strict=True))
        none = [t for t in span.index if len(usdt[t]) < 6 and t != "BTC"]
        btc = dict(zip(none, pool.map(lambda t: binance_months(f"{t}BTC"), none), strict=True))
        jobs = []
        for t in span.index:
            quote, months = ("BTC", btc[t]) if len(btc.get(t, [])) > len(usdt[t]) else ("USDT", usdt[t])
            lo, hi = span.loc[t, "min"].strftime("%Y-%m"), span.loc[t, "max"].strftime("%Y-%m")
            jobs += [(t, quote, m) for m in months if m[5:] in ("02", "05", "08", "11") and lo <= m <= hi]
        got = list(pool.map(lambda j: binance_month(f"{j[0]}{j[1]}", j[2]), jobs))
    bad = [j for j, (_, ok) in zip(jobs, got, strict=True) if not ok]
    if bad:
        raise RuntimeError(f"{len(bad)} Binance files failed their checksum or download, for example {bad[:3]}")
    df = pd.concat([pd.DataFrame({"date": s.index, "ticker": t, "quote": q, "close": s.to_numpy()}) for (t, q, _), (s, _) in zip(jobs, got, strict=True)])
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    FRESH.add("verify/binance_sample.parquet")
    (CACHE / "binance_files.json").write_text(json.dumps({"files": len(jobs)}), encoding="utf-8")
    return df


def crypto_checks(offline: bool) -> list[dict]:
    cm = pd.read_parquet(DATA_DIR / "raw" / "real_cm" / "crypto_panel.parquet")
    cm["date"] = pd.to_datetime(cm["date"])
    px = {t: g.set_index("date")["close"] for t, g in cm.groupby("ticker")}
    bn = binance_sample(cm, offline)
    files = json.loads((CACHE / "binance_files.json").read_text(encoding="utf-8"))["files"]
    res = {}
    for t, g in bn.groupby("ticker"):
        own = px[t] / px["BTC"] if g["quote"].iloc[0] == "BTC" else px[t]
        r = compare_returns(own, g.set_index("date")["close"].sort_index())
        if r:
            res[t] = r["corr"]
    good = [t for t, c in res.items() if c >= MIN_CORR]
    low = ", ".join(f"{t} {res[t]:.2f}" for t in sorted(res, key=res.get) if t not in good) or "none"
    absent = sorted(set(px) - set(res))
    out = [check("crypto-binance", "Coin Metrics crypto prices", "Binance public file archive", "share of coins whose daily returns correlate at least 0.95",
                 len(good) / len(res), MIN_SHARE,
                 f"{len(res)} of {len(px)} coins compared, {files} files, each matching Binance's own SHA-256 checksum. Median correlation {np.median(list(res.values())):.3f}. "
                 f"Below 0.95: {low}. Not compared: {', '.join(absent)}.")]
    f = KAGGLE / "btc_1min" / "bitcoin-historical-data" / "btcusd_1-min_data.csv"
    if f.exists():
        parts = []
        for c in pd.read_csv(f, usecols=["Timestamp", "Close"], chunksize=1_000_000):
            c = c.dropna()
            parts.append(c[c["Timestamp"].astype("int64") % 86_400 == 86_340])
        d = pd.concat(parts)
        s = pd.Series(d["Close"].to_numpy(), index=pd.to_datetime(d["Timestamp"].astype("int64"), unit="s").dt.normalize())
        r = compare_returns(px["BTC"], s[~s.index.duplicated()])
        out.append(check("btc-bitstamp", "Coin Metrics Bitcoin price", "Bitstamp one-minute bars (Kaggle)", "correlation of daily returns", r["corr"], MIN_CORR,
                         f"{r['n']:,} days. Median daily gap {r['median_abs_gap'] * 100:.3f} percentage points."))
    btc = pd.read_csv(DATA_DIR / "raw" / "coinmetrics" / "btc.csv", low_memory=False, parse_dates=["time"]).set_index("time")
    diff = (btc["HashRate"] * 1e12 * 86_400 / (btc["BlkCnt"] * 2**32)).dropna()
    adj = pd.DataFrame(json.loads((DATA_DIR / "open" / "mempool_difficulty.json").read_text(encoding="utf-8")))
    epoch = pd.Series(adj[2].astype(float).to_numpy(), index=pd.to_datetime(adj[0], unit="s")).sort_index()
    ok = []
    for a, b in zip(epoch.index[:-1], epoch.index[1:], strict=True):
        w = diff[(diff.index > a.normalize()) & (diff.index < b.normalize())]
        if len(w) > 3:
            ok.append(abs(w.median() / epoch[a] - 1) < 1e-4)
    out.append(check("difficulty", "Bitcoin mining difficulty (Coin Metrics)", "mempool.space", "share of adjustment periods equal within 0.01%", float(np.mean(ok)), EXACT,
                     f"{sum(ok)} of {len(ok)} periods match."))
    return out


def equity_checks(offline: bool) -> list[dict]:
    p = pd.read_parquet(DATA_DIR / "raw" / "real" / "equities_panel.parquet")
    p["date"] = pd.to_datetime(p["date"])
    px = p.pivot_table(index="date", columns="ticker", values="close")
    rets = px.pct_change(fill_method=None)
    f = pd.read_csv(io.BytesIO(fetch(FRED, "fred_sp500.csv", offline)), na_values=".")
    fred = pd.Series(f["SP500"].to_numpy(), index=pd.to_datetime(f["observation_date"])).dropna()
    z = zipfile.ZipFile(DATA_DIR / "open" / "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip")
    rows = [x.split(",") for x in z.read(z.namelist()[0]).decode("latin1").splitlines() if re.match(r"\s*\d{8},", x)]
    market = pd.Series([(float(x[1]) + float(x[6])) / 100 for x in rows], index=pd.to_datetime([x[0].strip() for x in rows]))

    spy = {int(q.stem): pd.read_csv(q) for q in (KAGGLE / "sp500_holdings").rglob("20*.csv") if q.stem.isdigit()}
    parts, covered = [], []
    for y in range(2017, 2026):
        w = spy.get(y - 1)
        if w is None:
            continue
        w = w.assign(Ticker=w["Ticker"].astype(str).str.replace("/", ".")).drop_duplicates("Ticker").set_index("Ticker")["Weight"]
        block = rets[rets.index.year == y].reindex(columns=[t for t in w.index if t in rets]).clip(-0.5, 0.5)
        use = w.reindex(block.columns)
        covered.append(use.sum() / w.sum())
        parts.append((block * use).sum(axis=1) / (block.notna() * use).sum(axis=1))
    rebuilt = pd.concat(parts)
    j = pd.concat([rebuilt, fred.pct_change()], axis=1, join="inner").dropna()
    out = [check("equity-index", "S&P 500 share prices", "official index level (FRED, St. Louis Fed)", "correlation of the rebuilt and the official index, daily returns",
                 j.iloc[:, 0].corr(j.iloc[:, 1]), MIN_CORR,
                 f"{len(j):,} days, 2017 to 2025. The index is rebuilt from our prices with the previous year's SPY fund weights; priced names hold {np.mean(covered) * 100:.0f}% of the weight.")]
    m = pd.concat([fred.pct_change(), market], axis=1, join="inner").dropna()
    out.append(check("market-factor", "Fama-French market factor", "official index level (FRED, St. Louis Fed)", "correlation of daily returns", m.iloc[:, 0].corr(m.iloc[:, 1]), MIN_CORR,
                     f"{len(m):,} days. The factor covers the whole US market, so a small gap is expected."))
    iex = KAGGLE / "sp500_2013_2018_biased" / "sandp500" / "all_stocks_5yr.csv"
    if iex.exists():
        d = pd.read_csv(iex, usecols=["date", "close", "Name"], parse_dates=["date"])
        cors = {}
        for t, g in d[d["date"] >= "2016-01-01"].groupby("Name"):
            if t in px:
                r = compare_returns(px[t], g.set_index("date")["close"], max_gap_days=5)
                if r:
                    cors[t] = r["corr"]
        low = sorted((t for t in cors if cors[t] < MIN_CORR), key=cors.get)
        out.append(check("equity-iex", "S&P 500 share prices", "IEX exchange prices 2016 to 2018 (Kaggle)", "share of companies whose daily returns correlate at least 0.95",
                         1 - len(low) / len(cors), MIN_SHARE, f"{len(cors)} companies. Median correlation {np.median(list(cors.values())):.3f}. Below 0.95: {', '.join(low) or 'none'}. {IEX_NOTE}"))

    hist = read_history(DATA_DIR / "open" / "sp500_history_fja05680.csv")
    norm = lambda s: {RENAMES.get(t, t).replace("/", ".").replace("-", ".") for t in s}  # noqa: E731
    found = [len(norm(members_on(hist, f"{y}-12-31")) & norm(set(spy[y]["Ticker"].astype(str)))) / len(spy[y]) for y in range(2016, 2025) if y in spy]
    out.append(check("members-spy", "S&P 500 membership history", "SPY fund holdings 2016 to 2024 (Kaggle)", "share of fund holdings that were members at year end", float(np.mean(found)), MIN_MEMBERS,
                     f"Lowest year {min(found) * 100:.1f}%. The fund file has one snapshot a year and uses some of today's symbols for past companies. {SPY_NOTE}"))
    wiki = parse_wikipedia_members(fetch(WIKI, "wikipedia_sp500.txt", offline).decode("utf-8"))
    now = hist["members"].iloc[-1]
    spans = membership_intervals(hist)
    start = spans[spans["end"].isna()].set_index("ticker")["start"]
    recent = [t for t, d in wiki.items() if d >= "2016-01-01" and t in start]
    same = [t for t in recent if abs((pd.Timestamp(start[t]) - pd.Timestamp(wiki[t])).days) <= 5]
    out.append(check("members-wikipedia", "S&P 500 membership history", "Wikipedia list of members", "overlap of the current member lists", set_overlap(set(now), set(wiki)), MIN_MEMBERS,
                     f"{len(now)} and {len(wiki)} symbols. Of {len(recent)} members added since 2016, {len(same)} have the same joining date within 5 days. "
                     "Both lists are kept by volunteers and may share sources."))
    return out


def elliptic_check() -> list[dict]:
    d = KAGGLE / "elliptic" / "elliptic-data-set" / "elliptic_bitcoin_dataset"
    cls = pd.read_csv(d / "elliptic_txs_classes.csv", dtype=str)
    steps = pd.read_csv(d / "elliptic_txs_features.csv", header=None, usecols=[1])[1].nunique()
    edges = sum(1 for _ in open(d / "elliptic_txs_edgelist.csv", encoding="utf-8")) - 1
    have = {"transactions": len(cls), "payments": edges, "time steps": int(steps), "illicit": int((cls["class"] == "1").sum()), "licit": int((cls["class"] == "2").sum())}
    return [check("elliptic", "Elliptic transaction graph", "counts in the original paper (Weber et al., 2019)", "share of published counts that match exactly",
                  float(np.mean([have[k] == v for k, v in ELLIPTIC.items()])), 1.0,
                  "; ".join(f"{v:,} {k}" for k, v in have.items()) + ". The labels are Elliptic's own and cannot be checked from outside.")]


def register(manifest: dict) -> list[str]:
    base = "raw/kaggle/elliptic/elliptic-data-set/elliptic_bitcoin_dataset/elliptic_txs_"
    entries = {
        f"real_elliptic_{part}": {"source": "Elliptic, Kaggle ellipticco/elliptic-data-set", "licence": "CC BY-NC-ND 4.0", "path": f"{base}{part}.csv", "rows": rows,
                                  "coverage": {"n_steps": 49}, "notes": "Real data. Never publish rows; aggregate metrics only."}
        for part, rows in (("features", 203_769), ("edgelist", 234_355), ("classes", 203_769))
    }
    for name, src, lic, path in (
        ("verify_fred_sp500", "FRED series SP500, Federal Reserve Bank of St. Louis", "S&P Dow Jones Indices copyright; local check only", "verify/fred_sp500.csv"),
        ("verify_wikipedia_sp500", "Wikipedia, List of S&P 500 companies", "CC BY-SA 4.0", "verify/wikipedia_sp500.txt"),
        ("verify_binance_sample", "Binance public file archive, data.binance.vision", "Public archive, local check only; rows never republished", "verify/binance_sample.parquet"),
    ):
        entries[name] = {"source": src, "licence": lic, "path": path, "coverage": {"use": "authenticity check only"}, "notes": "Used by scripts/verify_data.py, not by any strategy."}
    return register_new(manifest, entries, FRESH)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use cached downloads only")
    args = ap.parse_args()
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(crypto_checks, args.offline), pool.submit(equity_checks, args.offline), pool.submit(elliptic_check)]
        crypto, equity, elliptic = (j.result() for j in jobs)
    manifest = load_manifest()
    if register(manifest):
        save_manifest(manifest)
    problems = verify_manifest(manifest)
    n = len(manifest["datasets"])
    checks = [*equity, *crypto, *elliptic, check("fingerprints", "Every registered file", "saved SHA-256 fingerprints", "share of files unchanged", 1 - len(problems) / n, 1.0, f"{n} files.")]
    OUT.write_text(json.dumps({"checked_on": datetime.now(UTC).date().isoformat(), "checks": checks}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{c['status']:>7}] {c['id']:<18} {c['value']} (needs {c['threshold']})  {c['detail']}")
    return 0 if all(c["status"] == "pass" for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
