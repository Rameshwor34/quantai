"""Data loaders: Kaggle download (token required), gap audit, Elliptic CSV loader,
open-source downloads and helpers that turn long panels into wide frames.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import requests

from quantai.config import DATA_DIR


class KaggleCredentialsMissing(RuntimeError):
    """Raised when no Kaggle API token is configured."""


def kaggle_credentials() -> tuple[str, str]:
    user = os.environ.get("KAGGLE_USERNAME", "").strip()
    key = os.environ.get("KAGGLE_KEY", "").strip()
    if user and key:
        return user, key
    for candidate in (Path.home() / ".kaggle" / "kaggle.json", Path(os.environ.get("KAGGLE_CONFIG_DIR", "")) / "kaggle.json"):
        if candidate.is_file():
            try:
                cfg = json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if cfg.get("username") and cfg.get("key"):
                return str(cfg["username"]), str(cfg["key"])
    raise KaggleCredentialsMissing(
        "No Kaggle API token. Create one at kaggle.com -> Account -> Create New API Token, "
        "put it in ~/.kaggle/kaggle.json or set KAGGLE_USERNAME and KAGGLE_KEY in .env."
    )


def kaggle_download(slug: str, dest: str | Path, *, unzip: bool = True, timeout: int = 120) -> Path:
    """Download a Kaggle dataset zip through the public API (dataset must be accepted on the site)."""
    user, key = kaggle_credentials()
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    url = f"https://www.kaggle.com/api/v1/datasets/download/{slug}"
    out = dest / f"{slug.replace('/', '__')}.zip"
    with requests.get(url, auth=(user, key), stream=True, timeout=timeout) as r:
        if r.status_code != 200:
            raise RuntimeError(f"Kaggle download failed for {slug}: HTTP {r.status_code}")
        tmp = out.with_suffix(".part")
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    fh.write(chunk)
        tmp.replace(out)
    if unzip:
        import zipfile

        with zipfile.ZipFile(out) as zf:
            target = dest / slug.split("/")[-1]
            target.mkdir(parents=True, exist_ok=True)
            for member in zf.infolist():
                # Guard against path traversal in archive member names.
                name = member.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):
                    continue
                zf.extract(member, target)
    return out


def read_table(path: str | Path) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() == ".parquet":
        return pl.read_parquet(p).to_pandas()
    if p.suffix.lower() == ".csv":
        return pd.read_csv(p)
    raise ValueError(f"unsupported table format: {p.suffix}")


def wide_from_long(
    long_df: pd.DataFrame,
    value_col: str = "close",
    date_col: str = "date",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """Pivot a long (date, ticker, value) frame to wide (date x ticker)."""
    df = long_df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    if df[date_col].isna().any() or df[ticker_col].isna().any() or df.duplicated([date_col, ticker_col]).any():
        raise ValueError("wide panel requires unique nonmissing (date, ticker) observations")
    wide = df.pivot(index=date_col, columns=ticker_col, values=value_col)
    wide = wide.sort_index()
    wide.index.name = "date"
    wide.columns.name = None
    return wide


def load_price_panel(path: str | Path) -> dict[str, pd.DataFrame]:
    """Load the long synthetic/Kaggle panel into wide close and volume frames."""
    from quantai.data.audit import schema_check

    long_df = read_table(path)
    checked = schema_check(long_df)
    if not checked["passed"]:
        raise ValueError(f"invalid price panel: {checked['issues']}")
    long_df[["close", "volume"]] = long_df[["close", "volume"]].apply(pd.to_numeric)
    close = wide_from_long(long_df, "close")
    volume = wide_from_long(long_df, "volume")
    close = close.astype(float)
    volume = volume.astype(float).reindex_like(close)
    return {"close": close, "volume": volume, "long": long_df}


def load_membership(path: str | Path) -> pd.DataFrame:
    from quantai.data.audit import membership_check

    df = read_table(path)
    checked = membership_check(df)
    if not checked["passed"]:
        raise ValueError(f"invalid membership: {checked['issues']}")
    df["ticker"] = df["ticker"].astype(str)
    df["start"] = pd.to_datetime(df["start"])
    if "end" in df.columns:
        df["end"] = pd.to_datetime(df["end"])
    return df


def audit_price_gaps(
    df: pd.DataFrame,
    *,
    date_col: str = "date",
    price_col: str = "close",
    volume_col: str | None = "volume",
    freq: str = "B",
) -> dict[str, Any]:
    """Audit a single-series bar frame for duplicates, zero-volume bars and gaps.

    Vendors make mistakes: splits, gaps, bad ticks. This returns a coverage report.
    """
    out: dict[str, Any] = {}
    if df is None or len(df) == 0:
        return {"rows": 0, "coverage_pct": 0.0, "gaps": [], "start": None, "end": None}
    d = df.copy()
    d[date_col] = pd.to_datetime(d[date_col])
    d = d.sort_values(date_col)
    n_raw = len(d)
    d = d.drop_duplicates(subset=[date_col], keep="last")
    out["duplicates"] = int(n_raw - len(d))
    out["rows"] = int(len(d))
    if volume_col and volume_col in d.columns:
        out["zero_volume_rows"] = int((pd.to_numeric(d[volume_col], errors="coerce").fillna(0) <= 0).sum())
    else:
        out["zero_volume_rows"] = 0
    bad_price = int((pd.to_numeric(d[price_col], errors="coerce") <= 0).sum())
    out["non_positive_prices"] = bad_price
    out["start"] = d[date_col].iloc[0].isoformat()
    out["end"] = d[date_col].iloc[-1].isoformat()
    expected = pd.date_range(d[date_col].iloc[0].normalize(), d[date_col].iloc[-1].normalize(), freq=freq)
    have = set(d[date_col].dt.normalize())
    missing = [ts for ts in expected if ts not in have]
    gaps: list[dict[str, Any]] = []
    if missing:
        start = prev = missing[0]
        count = 1
        for ts in missing[1:]:
            if (expected.get_loc(ts) - expected.get_loc(prev)) == 1:
                prev = ts
                count += 1
            else:
                gaps.append({"start": start.date().isoformat(), "end": prev.date().isoformat(), "bars": count})
                start = prev = ts
                count = 1
        gaps.append({"start": start.date().isoformat(), "end": prev.date().isoformat(), "bars": count})
    out["missing_bars"] = int(len(missing))
    out["gaps"] = gaps[:50]
    out["expected_bars"] = int(len(expected))
    out["coverage_pct"] = round(100.0 * len(d) / max(1, len(expected)), 2)
    return out


def load_elliptic(raw_dir: str | Path, out_dir: str | Path | None = None) -> dict[str, Any]:
    """Load the Elliptic Bitcoin dataset (CC BY-NC-ND 4.0) into parquet.

    Files expected: ``elliptic_txs_features.csv`` (no header: txId, step, 165 features),
    ``elliptic_txs_classes.csv`` (txId, class: '1' illicit, '2' licit, 'unknown'),
    ``elliptic_txs_edgelist.csv`` (txId1, txId2).

    Raw or modified rows must NOT be republished; only aggregate metrics may ship.
    """
    raw = Path(raw_dir)
    feats = pd.read_csv(raw / "elliptic_txs_features.csv", header=None)
    feats.columns = ["tx_id", "step"] + [f"f{i}" for i in range(feats.shape[1] - 2)]
    classes = pd.read_csv(raw / "elliptic_txs_classes.csv")
    classes["label"] = classes["class"].map({"1": 1, "2": 0}).fillna(-1).astype(int)
    nodes = feats.merge(classes[["txId", "label"]], left_on="tx_id", right_on="txId", how="left").drop(columns=["txId"])
    nodes["label"] = nodes["label"].fillna(-1).astype(int)
    edges = pd.read_csv(raw / "elliptic_txs_edgelist.csv")
    edges.columns = ["src_tx", "dst_tx"]
    if out_dir is not None:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        pl.from_pandas(nodes).write_parquet(out / "elliptic_nodes.parquet")
        pl.from_pandas(edges).write_parquet(out / "elliptic_edges.parquet")
    return {"nodes": nodes, "edges": edges}


def load_elliptic_parquet(path_dir: str | Path) -> dict[str, Any]:
    """Load the parquet form produced by `load_elliptic` or the synthetic generator."""
    d = Path(path_dir)
    nodes = pl.read_parquet(d / "elliptic_nodes.parquet").to_pandas()
    edges = pl.read_parquet(d / "elliptic_edges.parquet").to_pandas()
    return {"nodes": nodes, "edges": edges}


# ---------------------------------------------------------------------------
# Open (non-Kaggle) sources. Downloads are recorded with SHA-256 in the manifest.
# ---------------------------------------------------------------------------

OPEN_SOURCES: list[dict[str, str]] = [
    {
        "name": "sp500_history_fja05680",
        "url": "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Historical%20Components.csv",
        "file": "open/sp500_history_fja05680.csv",
        "job": "Intra-year S&P 500 membership changes (patch annual snapshots)",
        "licence": "check repository",
    },
    {
        "name": "ken_french_five_factors_daily",
        "url": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
        "file": "open/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
        "job": "Factor attribution of the real equity campaign (backtest.attribution)",
        "licence": "research use, check Ken French library page",
    },
    {
        "name": "ken_french_momentum_daily",
        "url": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip",
        "file": "open/F-F_Momentum_Factor_daily_CSV.zip",
        "job": "Momentum factor for the same regression",
        "licence": "research use, check Ken French library page",
    },
    {
        "name": "mempool_difficulty",
        "url": "https://mempool.space/api/v1/mining/difficulty-adjustments",
        "file": "open/mempool_difficulty.json",
        "job": "Bitcoin difficulty history (mining simulation)",
        "licence": "public API, check terms",
    },
    {
        "name": "mempool_hashrate",
        "url": "https://mempool.space/api/v1/mining/hashrate/3y",
        "file": "open/mempool_hashrate.json",
        "job": "Bitcoin hashrate history (mining simulation)",
        "licence": "public API, check terms",
    },
]


def download_open_sources(dest: str | Path | None = None, *, timeout: int = 60) -> list[dict[str, Any]]:
    """Fetch the public non-Kaggle sources into ``data/open``. Returns a status list."""
    base = Path(dest) if dest is not None else DATA_DIR
    results: list[dict[str, Any]] = []
    for src in OPEN_SOURCES:
        target = base / src["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        status: dict[str, Any] = {"name": src["name"], "url": src["url"], "file": src["file"]}
        try:
            t0 = time.time()
            with requests.get(src["url"], timeout=timeout, headers={"User-Agent": "quantai-f7/0.1"}) as r:
                r.raise_for_status()
                target.write_bytes(r.content)
            from quantai.data.manifest import sha256_file

            status.update(
                {
                    "ok": True,
                    "bytes": target.stat().st_size,
                    "sha256": sha256_file(target),
                    "seconds": round(time.time() - t0, 2),
                    "fetched_at": pd.Timestamp.utcnow().isoformat(),
                }
            )
        except Exception as exc:  # noqa: BLE001
            status.update({"ok": False, "error": str(exc)[:300]})
        results.append(status)
    return results


def ensure_no_nan_columns(frame: pd.DataFrame, min_obs: int = 20) -> list[str]:
    return [c for c in frame.columns if frame[c].notna().sum() >= min_obs and np.isfinite(frame[c].dropna()).all()]
