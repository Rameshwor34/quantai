"""Download the guide's Kaggle datasets through the public (anonymous) endpoint.

No Kaggle token is needed: every dataset below is public and the download endpoint
returns a zip with HTTP 200. Raw data stays in data/ (git-ignored). Never publish
Elliptic rows.

Usage:  python scripts/download_kaggle_anon.py [--only name1,name2] [--skip name]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW = DATA_DIR / "raw"

DATASETS: dict[str, dict] = {
    "elliptic": {"slug": "ellipticco/elliptic-data-set", "large": False},
    "sp500_holdings": {"slug": "devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024", "large": False},
    "us_stocks_prices": {"slug": "borismarjanovic/price-volume-data-for-all-us-stocks-etfs", "large": False},
    "delisted_archive": {"slug": "rodas86/arandkei-historical-delisted-assets-archive", "large": False},
    "sp500_stocks_recent": {"slug": "andrewmvd/sp-500-stocks", "large": False},
    "sp500_2013_2018_biased": {"slug": "camnugent/sandp500", "large": False},
    "btc_1min": {"slug": "mczielinski/bitcoin-historical-data", "large": False},
    "binance_full_history": {"slug": "jorijnsmit/binance-full-history", "large": True},
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_one(name: str, *, include_large: bool = False) -> dict:
    spec = DATASETS[name]
    if spec["large"] and not include_large:
        return {"name": name, "ok": False, "skipped": True, "reason": "large; pass --include-large"}
    slug = spec["slug"]
    dest = RAW / "kaggle" / name
    dest.mkdir(parents=True, exist_ok=True)
    url = f"https://www.kaggle.com/api/v1/datasets/download/{slug}"
    zip_path = dest / f"{slug.replace('/', '__')}.zip"
    print(f"[dl] {name}: {slug}", flush=True)
    t0 = time.time()
    with requests.get(url, stream=True, timeout=300, headers={"User-Agent": "quantai-f7/0.1"}) as r:
        if r.status_code != 200:
            return {"name": name, "ok": False, "error": f"HTTP {r.status_code}"}
        tmp = zip_path.with_suffix(".part")
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    fh.write(chunk)
        tmp.replace(zip_path)
    dt = time.time() - t0
    # unzip
    extracted = dest / slug.split("/")[-1]
    extracted.mkdir(parents=True, exist_ok=True)
    n_files = 0
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            name_m = member.filename.replace("\\", "/")
            if name_m.startswith("/") or ".." in name_m.split("/"):
                continue
            zf.extract(member, extracted)
            if not member.is_dir():
                n_files += 1
    return {
        "name": name,
        "ok": True,
        "slug": slug,
        "zip": str(zip_path.relative_to(ROOT)),
        "zip_bytes": zip_path.stat().st_size,
        "zip_sha256": sha256_file(zip_path),
        "extracted_dir": str(extracted.relative_to(ROOT)),
        "n_files": n_files,
        "seconds": round(dt, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="comma-separated dataset keys")
    ap.add_argument("--skip", default=None, help="comma-separated dataset keys")
    ap.add_argument("--include-large", action="store_true")
    args = ap.parse_args()

    names = list(DATASETS)
    if args.only:
        names = [n for n in names if n in set(args.only.split(","))]
    if args.skip:
        skip = set(args.skip.split(","))
        names = [n for n in names if n not in skip]

    results = []
    for n in names:
        try:
            results.append(download_one(n, include_large=args.include_large))
        except Exception as exc:  # noqa: BLE001
            results.append({"name": n, "ok": False, "error": str(exc)[:300]})
            print(f"[dl] {n}: FAILED {exc}", flush=True)
        else:
            r = results[-1]
            if r.get("ok"):
                print(f"[dl] {n}: OK zip={r['zip_bytes']} files={r['n_files']} {r['seconds']}s", flush=True)
            elif r.get("skipped"):
                print(f"[dl] {n}: skipped ({r['reason']})", flush=True)
            else:
                print(f"[dl] {n}: FAILED {r.get('error')}", flush=True)

    out = ROOT / "data" / "kaggle_download_report.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    ok = all(r.get("ok") or r.get("skipped") for r in results)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
