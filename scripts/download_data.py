"""Download real datasets listed in the guide's register (needs a Kaggle API token).

Usage:
  python scripts/download_data.py --list
  python scripts/download_data.py --open-only                 # public non-Kaggle sources
  python scripts/download_data.py --dataset elliptic          # one Kaggle dataset
  python scripts/download_data.py --dataset all --licence "see page" --include-large
  python scripts/download_data.py --dataset equities_holdings --licence "CC0"

Raw data stays in data/ (git-ignored). Never commit it. Never publish Elliptic rows.
Every downloaded file is recorded in data/manifest.yaml with its SHA-256.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import DATA_DIR, MANIFEST_PATH  # noqa: E402
from quantai.data.loaders import (  # noqa: E402
    KaggleCredentialsMissing,
    audit_price_gaps,
    download_open_sources,
    kaggle_credentials,
    load_elliptic,
)
from quantai.data.manifest import (  # noqa: E402
    load_manifest,
    register_dataset,
    save_manifest,
    sha256_file,
    verify_manifest,
)
from quantai.data.register import KAGGLE_REGISTER  # noqa: E402

# Dataset name -> (Kaggle slug, default licence known from the guide, size hint)
KAGGLE_DATASETS: dict[str, dict] = {
    "elliptic": {
        "slug": "ellipticco/elliptic-data-set",
        "licence": "CC BY-NC-ND 4.0",
        "job": "BTC-X core: 203,769 tx, 234,355 edges, 49 steps; about 690 MB",
        "large": False,
    },
    "sp500_holdings": {
        "slug": "devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024",
        "licence": None,
        "job": "Point-in-time S&P 500 membership (annual snapshots)",
        "large": False,
    },
    "us_stocks_prices": {
        "slug": "borismarjanovic/price-volume-data-for-all-us-stocks-etfs",
        "licence": None,
        "job": "Long equity price history to 2017",
        "large": False,
    },
    "delisted_archive": {
        "slug": "rodas86/arandkei-historical-delisted-assets-archive",
        "licence": "CC BY 4.0",
        "job": "Fill prices of delisted names",
        "large": False,
    },
    "sp500_stocks_recent": {
        "slug": "andrewmvd/sp-500-stocks",
        "licence": None,
        "job": "Recent out-of-time check (confirm slug)",
        "large": False,
    },
    "sp500_2013_2018_biased": {
        "slug": "camnugent/sandp500",
        "licence": None,
        "job": "Negative control: quantify survivorship bias, 2013-2018",
        "large": False,
    },
    "btc_1min": {
        "slug": "mczielinski/bitcoin-historical-data",
        "licence": None,
        "job": "BTC 1-minute bars: regimes, costs, mining revenue",
        "large": False,
    },
    "binance_full_history": {
        "slug": "jorijnsmit/binance-full-history",
        "licence": None,
        "job": "Cross-section of crypto; take 50 pairs or fewer",
        "large": True,
    },
}


def _first_csv(directory: Path) -> Path | None:
    csvs = sorted(directory.rglob("*.csv"))
    return csvs[0] if csvs else None


def _audit_csv(csv_path: Path) -> dict:
    try:
        df = pd.read_csv(csv_path, nrows=200_000)
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)[:200]}
    lower = {c.lower(): c for c in df.columns}
    date_col = next((lower[c] for c in ("date", "timestamp", "time", "datetime", "unix") if c in lower), None)
    if date_col is None:
        return {"columns": list(df.columns)[:20], "rows_sampled": len(df)}
    out = {"columns": list(df.columns)[:20], "rows_sampled": len(df)}
    try:
        d = df[[date_col]].copy()
        if pd.api.types.is_numeric_dtype(d[date_col]):
            unit = "ms" if d[date_col].abs().max() > 1e11 else "s"
            d[date_col] = pd.to_datetime(d[date_col], unit=unit)
        else:
            d[date_col] = pd.to_datetime(d[date_col])
        span_days = max(1, (d[date_col].max() - d[date_col].min()).days)
        out.update({"start": str(d[date_col].min()), "end": str(d[date_col].max()), "span_days": int(span_days)})
        close_col = next((lower[c] for c in ("close", "price", "adj close") if c in lower), None)
        vol_col = next((lower[c] for c in ("volume", "volumeto", "volumefrom") if c in lower), None)
        if close_col:
            freq = "D" if span_days < 4000 else "B"
            out["gap_audit"] = audit_price_gaps(
                df, date_col=date_col, price_col=close_col, volume_col=vol_col, freq=freq
            )
    except Exception as exc:  # noqa: BLE001
        out["audit_error"] = str(exc)[:200]
    return out


def download_kaggle(name: str, *, licence: str | None, include_large: bool) -> dict:
    from quantai.data.loaders import kaggle_download

    spec = KAGGLE_DATASETS[name]
    if spec["large"] and not include_large:
        raise RuntimeError(f"{name} is large (~12 GB); pass --include-large and make sure disk has room")
    dest = DATA_DIR / "raw" / name
    print(f"[download] {name}: {spec['slug']} -> {dest}")
    zip_path = kaggle_download(spec["slug"], dest, unzip=True)
    files = [f for f in dest.rglob("*") if f.is_file()]
    total = sum(f.stat().st_size for f in files)
    lic = licence or spec["licence"]
    coverage: dict = {"unzipped_bytes": total, "n_files": len(files), "zip_sha256": sha256_file(zip_path)}
    notes = spec["job"]
    if name == "elliptic":
        raw_dir = next((p.parent for p in dest.rglob("elliptic_txs_features.csv")), None)
        if raw_dir is None:
            raise RuntimeError("Elliptic CSVs not found after unzip")
        loaded = load_elliptic(raw_dir, out_dir=dest / "parquet")
        nodes, edges = loaded["nodes"], loaded["edges"]
        coverage.update(
            {
                "n_nodes": int(len(nodes)),
                "n_edges": int(len(edges)),
                "n_steps": int(nodes["step"].max()),
                "n_illicit": int((nodes["label"] == 1).sum()),
                "n_licit": int((nodes["label"] == 0).sum()),
                "n_unknown": int((nodes["label"] == -1).sum()),
            }
        )
        notes += ". Parquet copy in data/raw/elliptic/parquet. Do NOT republish rows."
    else:
        csv = _first_csv(dest)
        if csv is not None:
            coverage.update(_audit_csv(csv))
    manifest = load_manifest()
    entry = register_dataset(
        manifest,
        f"kaggle_{name}",
        source=f"Kaggle {spec['slug']}",
        licence=lic or "UNCONFIRMED - check the Kaggle page before use",
        path=str(dest.relative_to(DATA_DIR)) + "/" + zip_path.name,
        timestamps=bool(coverage.get("start") or name == "elliptic"),
        rows=coverage.get("n_nodes") or coverage.get("rows_sampled"),
        coverage=coverage,
        notes=notes,
    )
    save_manifest(manifest, MANIFEST_PATH)
    return {"dataset": name, "ok": True, "entry": entry}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default=None, help="Kaggle dataset key (or 'all')")
    ap.add_argument("--open-only", action="store_true", help="download only public non-Kaggle sources")
    ap.add_argument("--include-large", action="store_true", help="allow the ~12 GB Binance dataset")
    ap.add_argument("--licence", default=None, help="explicit licence string to record (required when the page says 'check page')")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        print("Kaggle datasets (key -> slug):")
        for k, v in KAGGLE_DATASETS.items():
            print(f"  {k:28s} {v['slug']}  [{'large' if v['large'] else 'normal'}]")
        print("\nRegister (guide):")
        for r in KAGGLE_REGISTER:
            print(f"  {r['slug']}")
        return 0

    rc = 0
    if args.open_only or args.dataset == "all":
        print("[download] public sources ...")
        results = download_open_sources(DATA_DIR)
        for r in results:
            print(f"  {'OK ' if r['ok'] else 'ERR'} {r['name']}: {r.get('bytes', r.get('error'))}")
        manifest = load_manifest()
        manifest["open_sources"] = results
        save_manifest(manifest, MANIFEST_PATH)

    if args.dataset and args.dataset != "all":
        if args.dataset not in KAGGLE_DATASETS:
            print(f"unknown dataset {args.dataset}; use --list")
            return 2
        names = [args.dataset]
    elif args.dataset == "all":
        names = [k for k, v in KAGGLE_DATASETS.items() if not v["large"] or args.include_large]
    else:
        names = []

    if names:
        try:
            kaggle_credentials()
        except KaggleCredentialsMissing as exc:
            print(f"[download] {exc}")
            return 1
        for name in names:
            try:
                res = download_kaggle(name, licence=args.licence, include_large=args.include_large)
                print(f"[download] {name}: OK sha256={res['entry']['sha256'][:12]}…")
            except Exception as exc:  # noqa: BLE001
                print(f"[download] {name}: FAILED: {exc}")
                rc = 1

    problems = verify_manifest(load_manifest(), DATA_DIR)
    if problems:
        print("[download] manifest problems:")
        for pr in problems:
            print("  -", pr)
    else:
        print("[download] manifest verified")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
