"""Build deterministic synthetic demo datasets and write data/manifest.yaml.

Usage:  python scripts/build_demo_data.py
These datasets are synthetic prototypes (licence-safe), not real market data.
Real data: python scripts/download_data.py (needs a Kaggle API token).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import DATA_DIR, MANIFEST_PATH  # noqa: E402
from quantai.data.loaders import audit_price_gaps  # noqa: E402
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, verify_manifest  # noqa: E402
from quantai.data.register import KAGGLE_REGISTER, NON_KAGGLE_REGISTER  # noqa: E402
from quantai.data.synthetic import (  # noqa: E402
    DRIFT_STEP,
    elliptic_to_frames,
    generate_btc_monthly,
    generate_crypto_panel,
    generate_elliptic_synthetic,
    generate_equity_panel,
    generate_example_graph,
)


def wide_to_long(wide, value_name: str):
    out = wide.reset_index().melt(id_vars=wide.index.name or "date", var_name="ticker", value_name=value_name)
    out = out.dropna(subset=[value_name])
    return out.rename(columns={wide.index.name or "date": "date"})


def main() -> None:
    t0 = time.time()
    raw = DATA_DIR / "raw" / "synthetic"
    proc = DATA_DIR / "processed" / "elliptic_synthetic"
    raw.mkdir(parents=True, exist_ok=True)
    proc.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()

    def kind_counts(mem):
        return {str(k): int(v) for k, v in mem["kind"].value_counts().items()}

    # ---------------- Equities ----------------
    eq = generate_equity_panel()
    long_eq = wide_to_long(eq["close"].rename_axis("date"), "close").merge(
        wide_to_long(eq["volume"].rename_axis("date"), "volume"), on=["date", "ticker"], how="left"
    )
    long_eq["date"] = long_eq["date"].dt.date.astype(str)
    long_eq = long_eq.sort_values(["date", "ticker"])
    pl.from_pandas(long_eq).write_parquet(raw / "equities_panel.parquet")
    mem_eq = eq["membership"].copy()
    mem_eq["start"] = mem_eq["start"].dt.date.astype(str)
    mem_eq["end"] = mem_eq["end"].apply(lambda d: None if d is None or (isinstance(d, float) and np.isnan(d)) else str(d.date()))
    pl.from_pandas(mem_eq).write_parquet(raw / "equities_membership.parquet")
    series0 = eq["close"].iloc[:, 0].dropna().reset_index()
    series0.columns = ["date", "close"]
    audit = audit_price_gaps(series0, freq="B")
    register_dataset(
        manifest,
        "synthetic_equities_v1",
        source="QuantAI synthetic generator (equities, 240 names, 2700 business days)",
        licence="CC0-1.0",
        path="raw/synthetic/equities_panel.parquet",
        timestamps=True,
        rows=len(long_eq),
        synthetic=True,
        coverage={
            "start": str(eq["dates"][0].date()),
            "end": str(eq["dates"][-1].date()),
            "n_days": int(len(eq["dates"])),
            "n_assets": int(len(eq["tickers"])),
            "survivors": kind_counts(eq["membership"]).get("survivor", 0),
            "delisted": kind_counts(eq["membership"]).get("delisted", 0),
            "late_listed": kind_counts(eq["membership"]).get("late", 0),
            "sample_series_coverage_pct": audit["coverage_pct"],
        },
        notes="NOT real market data. Surviving, delisted and late-listed names are simulated.",
    )
    register_dataset(
        manifest,
        "synthetic_equities_membership_v1",
        source="QuantAI synthetic generator (equity listing intervals)",
        licence="CC0-1.0",
        path="raw/synthetic/equities_membership.parquet",
        timestamps=True,
        rows=len(mem_eq),
        synthetic=True,
        coverage={"start": str(eq["dates"][0].date()), "end": str(eq["dates"][-1].date()), "n_assets": len(mem_eq)},
        notes="Point-in-time listing intervals (start, end; end empty = still listed).",
    )

    # ---------------- Crypto ----------------
    cr = generate_crypto_panel()
    long_cr = wide_to_long(cr["close"].rename_axis("date"), "close").merge(
        wide_to_long(cr["volume"].rename_axis("date"), "volume"), on=["date", "ticker"], how="left"
    )
    long_cr["date"] = long_cr["date"].dt.date.astype(str)
    long_cr = long_cr.sort_values(["date", "ticker"])
    pl.from_pandas(long_cr).write_parquet(raw / "crypto_panel.parquet")
    mem_cr = cr["membership"].copy()
    mem_cr["start"] = mem_cr["start"].dt.date.astype(str)
    mem_cr["end"] = mem_cr["end"].apply(lambda d: None if d is None or (isinstance(d, float) and np.isnan(d)) else str(d.date()))
    pl.from_pandas(mem_cr).write_parquet(raw / "crypto_membership.parquet")
    register_dataset(
        manifest,
        "synthetic_crypto_v1",
        source="QuantAI synthetic generator (crypto, 50 pairs, 2700 calendar days)",
        licence="CC0-1.0",
        path="raw/synthetic/crypto_panel.parquet",
        timestamps=True,
        rows=len(long_cr),
        synthetic=True,
        coverage={
            "start": str(cr["dates"][0].date()),
            "end": str(cr["dates"][-1].date()),
            "n_days": int(len(cr["dates"])),
            "n_pairs": int(len(cr["tickers"])),
            "current": kind_counts(cr["membership"]).get("current", 0),
            "dead": kind_counts(cr["membership"]).get("dead", 0),
            "late_listed": kind_counts(cr["membership"]).get("late", 0),
        },
        notes="NOT real market data. Includes dead coins and late listings.",
    )
    register_dataset(
        manifest,
        "synthetic_crypto_membership_v1",
        source="QuantAI synthetic generator (crypto listing intervals)",
        licence="CC0-1.0",
        path="raw/synthetic/crypto_membership.parquet",
        timestamps=True,
        rows=len(mem_cr),
        synthetic=True,
        coverage={"start": str(cr["dates"][0].date()), "end": str(cr["dates"][-1].date()), "n_pairs": len(mem_cr)},
        notes="Point-in-time listing intervals (start, end; end empty = still listed).",
    )

    # ---------------- BTC-X synthetic graph ----------------
    print("[demo] generating synthetic Elliptic-style graph (203,769 nodes / 234,355 edges) ...", flush=True)
    graph = generate_elliptic_synthetic()
    nodes, edges = elliptic_to_frames(graph)
    pl.from_pandas(nodes).write_parquet(proc / "elliptic_nodes.parquet")
    pl.from_pandas(edges).write_parquet(proc / "elliptic_edges.parquet")
    labels = graph["labels"]
    register_dataset(
        manifest,
        "synthetic_elliptic_v1",
        source="QuantAI synthetic generator (Elliptic-like graph: 203,769 nodes, 234,355 edges, 49 steps, 23 features)",
        licence="CC0-1.0",
        path="processed/elliptic_synthetic/elliptic_nodes.parquet",
        timestamps=True,
        rows=len(nodes),
        synthetic=True,
        coverage={
            "n_nodes": int(len(nodes)),
            "n_edges": int(len(edges)),
            "n_steps": 49,
            "n_features": 23,
            "n_illicit": int((labels == 1).sum()),
            "n_licit": int((labels == 0).sum()),
            "n_unknown": int((labels == -1).sum()),
            "unknown_share": round(float((labels == -1).mean()), 4),
            "drift_step": DRIFT_STEP,
        },
        notes="Licence-safe synthetic graph using Elliptic's public counts and schema only. Contains no Elliptic rows.",
    )
    edge_hash = __import__("hashlib").sha256((proc / "elliptic_edges.parquet").read_bytes()).hexdigest()
    manifest["datasets"]["synthetic_elliptic_edges_v1"] = {
        "source": "QuantAI synthetic generator (Elliptic-like temporal edges)",
        "licence": "CC0-1.0",
        "path": "processed/elliptic_synthetic/elliptic_edges.parquet",
        "sha256": edge_hash,
        "bytes": (proc / "elliptic_edges.parquet").stat().st_size,
        "rows": int(len(edges)),
        "timestamps": True,
        "coverage": {"n_edges": int(len(edges)), "n_steps": 49},
        "synthetic": True,
        "notes": "Edge list for synthetic_elliptic_v1. Contains no Elliptic rows.",
        "admission": {
            "named_source": True,
            "usable_licence": True,
            "point_in_time_timestamps": True,
            "measured_coverage": True,
            "sha256": True,
        },
    }

    # ---------------- BTC monthly synthetic ----------------
    btc = generate_btc_monthly()
    btc_out = btc.copy()
    btc_out["month"] = btc_out["month"].dt.date.astype(str)
    pl.from_pandas(btc_out).write_parquet(raw / "btc_monthly.parquet")
    register_dataset(
        manifest,
        "synthetic_btc_monthly_v1",
        source="QuantAI synthetic generator (BTC monthly price and difficulty)",
        licence="CC0-1.0",
        path="raw/synthetic/btc_monthly.parquet",
        timestamps=True,
        rows=len(btc_out),
        synthetic=True,
        coverage={
            "start": str(btc["month"].iloc[0].date()),
            "end": str(btc["month"].iloc[-1].date()),
            "months": int(len(btc)),
        },
        notes="Simulated with the guide's difficulty model. NOT real data.",
    )

    # ---------------- Example graph for the web screen ----------------
    example = generate_example_graph()
    ex_path = DATA_DIR / "processed" / "example_graph.json"
    ex_path.write_text(json.dumps(example), encoding="utf-8")
    register_dataset(
        manifest,
        "synthetic_example_graph_v1",
        source="QuantAI synthetic generator (small example graph for the web screen)",
        licence="CC0-1.0",
        path="processed/example_graph.json",
        timestamps=True,
        rows=len(example["nodes"]),
        synthetic=True,
        coverage={"n_nodes": len(example["nodes"]), "n_edges": len(example["edges"]), "synthetic": True},
        notes="Licence-safe synthetic example graph. Contains no Elliptic rows.",
    )

    manifest["register"] = KAGGLE_REGISTER
    manifest["non_kaggle_register"] = NON_KAGGLE_REGISTER
    manifest["notes"] = (
        "Admission gate: named source, usable licence, point-in-time timestamps, measured coverage, SHA-256. "
        "Synthetic entries are prototypes for offline demos and tests. Real Kaggle data requires scripts/download_data.py."
    )
    save_manifest(manifest, MANIFEST_PATH)
    # Verify what this script wrote. Real datasets are local-only (never in git), so on a clean clone
    # their manifest entries have no file: report them, do not fail the synthetic build.
    datasets = manifest.get("datasets") or {}
    synthetic = [n for n, e in datasets.items() if e.get("synthetic")]
    local_only = [n for n, e in datasets.items()
                  if not e.get("synthetic") and not (DATA_DIR / str(e.get("path", ""))).exists()]
    if local_only:
        print(f"[demo] note: {len(local_only)} non-synthetic dataset(s) registered but not on this machine "
              f"(local-only data, verified by scripts/download_data.py): {', '.join(local_only)}")
    problems = verify_manifest(manifest, DATA_DIR, names=synthetic)
    if problems:
        print("[demo] MANIFEST PROBLEMS:")
        for pr in problems:
            print("  -", pr)
        raise SystemExit(1)
    total = sum(f.stat().st_size for f in DATA_DIR.rglob("*") if f.is_file())
    print(f"[demo] manifest OK: {len(manifest['datasets'])} datasets, data/ = {total / 1e6:.1f} MB, {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
