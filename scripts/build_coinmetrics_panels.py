#!/usr/bin/env python
"""Download Coin Metrics community data and build the real-data inputs that need no Kaggle token.

Sources (both served from GitHub, so they work where Kaggle, Yahoo and mempool.space are blocked):

- Coin Metrics community archive, https://github.com/coinmetrics/data (CC BY-NC 4.0).
  The script reads per-asset CSVs from a local checkout (``--cm-dir``) or, for BTC only,
  downloads ``csv/btc.csv`` directly.
- fja05680/sp500 point-in-time S&P 500 membership history (MIT), already listed in
  ``quantai.data.loaders`` open sources.

Outputs (git-ignored, recorded with SHA-256 in data/manifest.yaml):

  data/raw/coinmetrics/btc.csv                       raw Coin Metrics BTC file
  data/raw/real_cm/btc_monthly.parquet               month, price, difficulty, ret_price (H4)
  data/raw/real_cm/crypto_panel.parquet              date, ticker, close, volume (units)
  data/raw/real_cm/crypto_membership.parquet         ticker, start, end (point-in-time top-N)
  artifacts/real_cm/data_report.json                 selection report (drops, dead coins, counts)

Usage:
  git clone --depth 1 https://github.com/coinmetrics/data ../coinmetrics-data
  python scripts/build_coinmetrics_panels.py --cm-dir ../coinmetrics-data/csv [--top-n 40] [--start 2017-01-01]

Non-commercial licence: do not republish the rows; publish aggregate results with attribution
("Source: Coin Metrics, Inc., CC BY-NC 4.0").
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.data.coinmetrics import (  # noqa: E402
    LICENCE,
    SOURCE,
    btc_monthly_from_daily,
    build_crypto_panel,
    read_btc_daily,
)
from quantai.data.manifest import load_manifest, register_dataset, save_manifest  # noqa: E402

BTC_URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv"


def fetch(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
        tmp.replace(dest)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cm-dir", type=Path, default=None, help="local Coin Metrics csv/ directory (for the crypto panel)")
    ap.add_argument("--top-n", type=int, default=40)
    ap.add_argument("--start", default="2017-01-01")
    ap.add_argument("--skip-panel", action="store_true", help="only build the BTC monthly series for H4")
    args = ap.parse_args()

    raw_cm = DATA_DIR / "raw" / "coinmetrics"
    out = DATA_DIR / "raw" / "real_cm"
    out.mkdir(parents=True, exist_ok=True)
    report_dir = ARTIFACTS_DIR / "real_cm"
    report_dir.mkdir(parents=True, exist_ok=True)

    btc_csv = raw_cm / "btc.csv"
    if args.cm_dir and (args.cm_dir / "btc.csv").exists():
        raw_cm.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.cm_dir / "btc.csv", btc_csv)
    elif not btc_csv.exists():
        print(f"[cm] downloading {BTC_URL}", flush=True)
        fetch(BTC_URL, btc_csv)

    daily = read_btc_daily(btc_csv)
    monthly = btc_monthly_from_daily(daily)
    monthly.to_parquet(out / "btc_monthly.parquet", index=False)
    print(f"[cm] btc monthly: {len(monthly)} months {monthly['month'].min().date()}..{monthly['month'].max().date()}")

    manifest = load_manifest()
    register_dataset(
        manifest,
        "coinmetrics_btc_daily",
        source=SOURCE + " (btc.csv)",
        licence=LICENCE,
        path="raw/coinmetrics/btc.csv",
        rows=int(len(daily)),
        coverage={"start": daily["date"].min().date().isoformat(), "end": daily["date"].max().date().isoformat()},
        notes="Real data. Difficulty recovered as HashRate*1e12*86400/(BlkCnt*2^32). Non-commercial: do not republish rows.",
    )
    register_dataset(
        manifest,
        "real_cm_btc_monthly",
        source="QuantAI monthly aggregate of coinmetrics_btc_daily",
        licence=LICENCE,
        path="raw/real_cm/btc_monthly.parquet",
        rows=int(len(monthly)),
        coverage={"start": monthly["month"].min().date().isoformat(), "end": monthly["month"].max().date().isoformat()},
        notes="Month-end price, block-weighted mean difficulty, monthly price return. Complete months only.",
    )

    report: dict = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": SOURCE,
        "licence": LICENCE,
        "btc_monthly": {"months": len(monthly), "start": str(monthly["month"].min().date()), "end": str(monthly["month"].max().date())},
    }
    if not args.skip_panel:
        if not args.cm_dir or not args.cm_dir.is_dir():
            raise SystemExit("--cm-dir is required for the crypto panel (a checkout of github.com/coinmetrics/data, csv/ folder)")
        built = build_crypto_panel(args.cm_dir, start=args.start, top_n=args.top_n)
        panel, mem = built["panel"], built["membership"]
        panel.to_parquet(out / "crypto_panel.parquet", index=False)
        mem.to_parquet(out / "crypto_membership.parquet", index=False)
        rep = built["report"]
        report["crypto_panel"] = rep
        register_dataset(
            manifest,
            "real_cm_crypto_panel",
            source=SOURCE,
            licence=LICENCE,
            path="raw/real_cm/crypto_panel.parquet",
            rows=int(len(panel)),
            coverage={
                "start": rep["start"],
                "end": rep["end"],
                "n_assets_ever_member": rep["n_ever_members"],
                "n_members_last_date": rep["n_members_last_date"],
                "ended_before_last_date": len(rep["ended_before_last_date"]),
            },
            notes=f"Real data. {rep['selection']}; top {rep['top_n']}. Stablecoins and wrapped copies removed by rule. "
            "Volume = reported spot USD volume / price (units).",
        )
        register_dataset(
            manifest,
            "real_cm_crypto_membership",
            source="QuantAI point-in-time membership from real_cm_crypto_panel volume ranks",
            licence=LICENCE,
            path="raw/real_cm/crypto_membership.parquet",
            rows=int(len(mem)),
            coverage={"start": rep["start"], "end": rep["end"], "n_assets": rep["n_ever_members"]},
            notes="Intervals per asset; an asset leaves when it drops out of the top-N or its data ends.",
        )
        print(
            f"[cm] crypto panel: {rep['rows']} rows, {rep['n_ever_members']} assets ever in the top-{rep['top_n']}, "
            f"{rep['n_members_last_date']} at the end, {len(rep['ended_before_last_date'])} ended early",
            flush=True,
        )
    save_manifest(manifest)
    (report_dir / "data_report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
