#!/usr/bin/env python
"""Vendor-error audit: schema checks on every local price panel + optional cross-source audit.

Usage:
  python scripts/audit_data.py
  python scripts/audit_data.py --compare data/raw/real/equities_panel.parquet other_vendor.parquet

For every dataset in data/manifest.yaml whose file is a ``*_panel.parquet`` present on this
machine: schema check (columns, dates, prices, volumes, duplicates), membership check against the
matching ``*_membership.parquet`` and a split / bad-tick / jump scan. With ``--compare A B`` it
also audits vendor A against vendor B on a deterministic sample of shared tickers (bar-to-bar
returns within 0.5%). Writes artifacts/data_audit.json. Never modifies or uploads data.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.data.audit import cross_source_audit, membership_check, schema_check, suspect_jumps  # noqa: E402
from quantai.data.manifest import load_manifest  # noqa: E402


def read_parquet(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path)


def audit_panel(name: str, entry: dict, path: Path) -> dict:
    panel = read_parquet(path)
    res: dict = {
        "dataset": name,
        "path": entry.get("path"),
        "synthetic": bool(entry.get("synthetic", False)),
        "schema": schema_check(panel),
    }
    mem_path = path.with_name(path.name.replace("_panel", "_membership"))
    if mem_path.exists():
        res["membership"] = membership_check(read_parquet(mem_path), panel)
    if res["schema"]["passed"]:
        jumps = suspect_jumps(panel)
        res["jumps"] = {
            "count": len(jumps),
            "by_kind": dict(Counter(j["kind"] for j in jumps)),
            "tickers": len({j["ticker"] for j in jumps}),
            "examples": jumps[:10],
        }
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--compare", nargs=2, metavar=("SOURCE_A", "SOURCE_B"), action="append", default=[],
                    help="two long price panels (date,ticker,close,volume) to audit against each other")
    ap.add_argument("--tol", type=float, default=0.005)
    ap.add_argument("--max-tickers", type=int, default=50)
    ap.add_argument("--out", type=Path, default=ARTIFACTS_DIR / "data_audit.json")
    args = ap.parse_args()

    manifest = load_manifest()
    panels: list[dict] = []
    skipped: list[str] = []
    for name, entry in (manifest.get("datasets") or {}).items():
        rel = str(entry.get("path", ""))
        if not rel.endswith("_panel.parquet"):
            continue
        path = DATA_DIR / rel
        if not path.exists():
            skipped.append(name)
            continue
        res = audit_panel(name, entry, path)
        panels.append(res)
        s = res["schema"]
        mem = res.get("membership", {})
        print(f"[audit] {name}: schema {'PASS' if s['passed'] else 'FAIL'} ({s['rows']} rows, {s['tickers']} tickers)"
              f"{'' if not mem else ' | membership ' + ('PASS' if mem['passed'] else 'FAIL')}"
              f" | jumps {res.get('jumps', {}).get('by_kind', {})}", flush=True)
        for msg in s["issues"] + s["warnings"] + mem.get("issues", []):
            print(f"         - {msg}", flush=True)

    cross: list[dict] = []
    for a, b in args.compare:
        res = cross_source_audit(read_parquet(Path(a)), read_parquet(Path(b)), tol=args.tol, max_tickers=args.max_tickers)
        res["source_a"], res["source_b"] = str(a), str(b)
        cross.append(res)
        rate = res.get("mismatch_rate")
        print(f"[audit] cross-source {a} vs {b}: {'PASS' if res['passed'] else 'FAIL'} "
              f"mismatch rate {rate if rate is None else f'{rate:.3%}'} over {res['compared_returns']} returns", flush=True)

    out = {
        "panels": panels,
        "skipped_not_on_disk": skipped,
        "cross_source": cross,
        "cross_source_note": (
            None if cross else
            "Not run: needs two vendors for the same tickers and dates (pass --compare A B). "
            "The synthetic demo has one source per market."
        ),
        "all_schema_checks_passed": bool(panels) and all(p["schema"]["passed"] for p in panels),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[audit] wrote {args.out}", flush=True)
    if not panels:
        print("[audit] no local panels found: run scripts/build_demo_data.py or scripts/build_real_panels.py", flush=True)


if __name__ == "__main__":
    main()
