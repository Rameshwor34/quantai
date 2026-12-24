#!/usr/bin/env python
"""Real-data pieces of the study that need no Kaggle token or price API.

1. H4 on real BTC data (Coin Metrics): the pre-registered test on the full sample, plus two
   labelled robustness checks (drift-only trend benchmark; out-of-sample from 2016 only).
2. S&P 500 survivorship measurement (fja05680 history): how much of each year's index a
   "today's members" universe misses. This is the size of the bias the point-in-time factor of
   the Alpha Survival Ladder removes on equities.

Inputs:  data/raw/real_cm/btc_monthly.parquet   (scripts/build_coinmetrics_panels.py)
         data/open/sp500_history_fja05680.csv   (scripts/download_data.py --open-only)
Outputs: artifacts/real_cm/h4_real.json, artifacts/real_cm/sp500_survivorship.json

The real crypto campaign (H1, H2, ladder, holdout) runs with run_campaign.py:
  QUANTAI_ARTIFACTS_DIR=artifacts/real_cm python scripts/run_campaign.py --data real_cm --markets crypto

Research and education only. Not financial advice. No live trading or mining.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.data.manifest import sha256_file  # noqa: E402
from quantai.data.sp500 import coverage_by_year, historical_members, members_on, read_history  # noqa: E402
from quantai.mine.h4 import h4_test  # noqa: E402

OUT = ARTIFACTS_DIR / "real_cm"
CM_NOTE = "Source: Coin Metrics, Inc. community data (github.com/coinmetrics/data), CC BY-NC 4.0. Aggregates only."


def native(obj):
    if isinstance(obj, dict):
        return {str(k): native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [native(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    return obj


def run_h4() -> dict:
    df = pd.read_parquet(DATA_DIR / "raw" / "real_cm" / "btc_monthly.parquet")
    df["month"] = pd.to_datetime(df["month"])
    data = (
        f"real BTC monthly series, {df['month'].min():%Y-%m} to {df['month'].max():%Y-%m} "
        "(month-end price; block-weighted mean difficulty recovered from Coin Metrics HashRate and BlkCnt)"
    )
    primary = h4_test(df, data=data, data_note=f"REAL DATA. {CM_NOTE}")
    late = df[df["month"] >= "2014-01-01"].reset_index(drop=True)
    sub = h4_test(late, data=data + ", estimation from 2014-01", data_note="Robustness, not pre-registered.")
    primary["robustness_oos_from_2016"] = {
        "pre_registered": False,
        "design": "same test, estimation window starts 2014-01 so forecasts start 2016-01 (mature ASIC era)",
        **{k: sub[k] for k in ("dm_statistic", "p_value", "oos_r2_vs_naive", "error_reduction_significant", "verdict")},
        "n_forecasts": sub["design"]["n_forecasts"],
        "drift_trend": {k: sub["robustness_drift_trend"][k] for k in ("dm_statistic", "p_value", "oos_r2", "error_reduction_significant")},
    }
    primary["series_tail"] = primary.pop("series")[-12:]
    return primary


def difficulty_crosscheck() -> dict | None:
    """Compare the difficulty recovered from Coin Metrics with mempool.space's list of difficulty adjustments."""
    path = DATA_DIR / "open" / "mempool_difficulty.json"
    if not path.exists():
        return None
    adj = pd.DataFrame(json.loads(path.read_text(encoding="utf-8")), columns=["ts", "height", "difficulty", "change"]).sort_values("ts")
    s = pd.Series(adj["difficulty"].to_numpy(), index=pd.to_datetime(adj["ts"], unit="s"))
    hourly = s.resample("h").last().ffill()  # difficulty is constant between adjustments
    ref = hourly.groupby(hourly.index.to_period("M")).mean()
    df = pd.read_parquet(DATA_DIR / "raw" / "real_cm" / "btc_monthly.parquet")
    ours = pd.Series(df["difficulty"].to_numpy(), index=pd.to_datetime(df["month"]).dt.to_period("M"))
    both = pd.concat([ours.rename("cm"), ref.rename("mempool")], axis=1, join="inner").loc["2012-01":]
    err = (both["cm"] / both["mempool"] - 1.0).abs()
    return {
        "months": len(both), "start": str(both.index[0]), "end": str(both.index[-1]),
        "median_abs_error": float(err.median()), "max_abs_error": float(err.max()), "worst_month": str(err.idxmax()),
        "note": "Coin Metrics is weighted by blocks, mempool.space by time, so small gaps in fast-growing months are expected.",
    }


def run_survivorship() -> dict | None:
    path = DATA_DIR / "open" / "sp500_history_fja05680.csv"
    if not path.exists():
        print(f"[real] {path} missing: run scripts/download_data.py --open-only", flush=True)
        return None
    h = read_history(path)
    last = h["date"].max()
    start = pd.Timestamp("2016-01-01")
    cands = historical_members(h, start, last)
    today = set(members_on(h, last))
    cov = coverage_by_year(h, today, range(2016, last.year + 1))
    return {
        "source": "fja05680/sp500 S&P 500 Historical Components (GitHub)",
        "sha256": sha256_file(path),
        "window": [start.date().isoformat(), last.date().isoformat()],
        "members_any_time_in_window": len(cands),
        "members_on_last_date": len(today),
        "left_index_in_window": len(cands - today),
        "share_left_pct": round(100.0 * len(cands - today) / len(cands), 1),
        "todays_members_cover_each_year": cov,
        "reading": (
            f"A universe of the {len(today)} members on {last.date()} holds only "
            f"{cov[0]['coverage_pct']}% of the names that were in the index on 2 January {cov[0]['year']}; "
            f"{len(cands - today)} of the {len(cands)} tickers that were members since {start.year} have left."
        ),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    h4 = run_h4()
    h4["generated_at"] = stamp
    h4["difficulty_crosscheck"] = difficulty_crosscheck()
    (OUT / "h4_real.json").write_text(json.dumps(native(h4), indent=1, allow_nan=False), encoding="utf-8")
    print(
        f"[real] H4: {h4['design']['n_forecasts']} forecasts {h4['design']['oos_start']}..{h4['design']['oos_end']} "
        f"DM={h4['dm_statistic']:.2f} p={h4['p_value']:.3f} R2={h4['oos_r2_vs_naive']:.3f} -> {h4['verdict']}",
        flush=True,
    )
    surv = run_survivorship()
    if surv:
        surv["generated_at"] = stamp
        (OUT / "sp500_survivorship.json").write_text(json.dumps(native(surv), indent=1), encoding="utf-8")
        print(f"[real] S&P 500: {surv['reading']}", flush=True)


if __name__ == "__main__":
    main()
