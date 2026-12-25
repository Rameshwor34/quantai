#!/usr/bin/env python
"""Build the public web data set (artifacts/public/web) and mirror it to apps/web/public/data.

Usage:  python scripts/export_web_data.py

Reads campaign artifacts (runs, ladder, hypotheses, holdout, BTC-X metrics, readings), computes
the Risk Studio payloads from synthetic returns sets, runs the leakage suite to record its
status, and writes public-safe JSON only (synthetic / aggregate; never raw data or Elliptic rows).
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR, DISCLAIMER, PUBLIC_DIR  # noqa: E402
from quantai.data.loaders import load_price_panel  # noqa: E402
from quantai.portfolio.risk import risk_analysis  # noqa: E402

WEB_OUT = PUBLIC_DIR / "web"
WEB_MIRROR = ROOT / "apps" / "web" / "public" / "data"

RISK_METHODS = ["hrp", "mean_variance", "equal_weight", "min_cvar"]
RISK_ALPHAS = [0.90, 0.95]
RISK_BOUNDS = (0.0, 1.0)
RISK_SET_IDS = ["equity_sectors", "crypto_majors", "multi_asset"]
N_RISK_DAYS = 1008

SECTOR_NAMES = [
    "Technology",
    "Health Care",
    "Financials",
    "Industrials",
    "Consumer",
    "Energy",
    "Materials",
    "Utilities",
]

LEAKAGE_TESTS = [
    ("truncation", "Truncation", "Features at time t are identical when all later rows are deleted."),
    ("canary", "Canary", "A planted future column must be caught."),
    ("shuffled_labels", "Shuffled labels", "Skill is about zero when labels are shuffled."),
    ("one_bar_delay", "One-bar delay", "A signal trades no earlier than the next bar."),
    ("cost_monotonicity", "Cost monotonicity", "Higher fees never raise net return."),
    ("universe", "Universe", "No ticker trades outside its membership dates."),
]


def native(obj):
    if isinstance(obj, dict):
        return {str(k): native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [native(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [native(v) for v in obj.tolist()]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, pd.Timestamp):
        return obj.date().isoformat()
    return obj


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(native(obj), fh, indent=1, allow_nan=False)


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() or None if out.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Returns sets (synthetic)
# ---------------------------------------------------------------------------

def build_returns_sets() -> dict[str, dict]:
    raw = DATA_DIR / "raw" / "synthetic"
    eq = load_price_panel(raw / "equities_panel.parquet")
    cr = load_price_panel(raw / "crypto_panel.parquet")

    eq_close = eq["close"]
    eq_rets = eq_close.pct_change(fill_method=None)
    # Only names listed on each date contribute (point-in-time membership from the panel itself).
    eq_cols = [str(c) for c in eq_close.columns]
    n_eq = len(eq_cols)
    per_sector = max(1, n_eq // len(SECTOR_NAMES))
    sectors: dict[str, pd.DataFrame] = {}
    for k, name in enumerate(SECTOR_NAMES):
        cols = eq_cols[k * per_sector : (k + 1) * per_sector]
        if k == len(SECTOR_NAMES) - 1:
            cols = eq_cols[k * per_sector :]
        sectors[name] = eq_rets[cols].mean(axis=1, skipna=True)
    sector_df = pd.DataFrame(sectors).dropna(how="all")

    cr_rets = cr["close"].pct_change(fill_method=None)
    cr_cols = [str(c) for c in cr_rets.columns]
    majors = [c for c in cr_cols[:10]]
    crypto_df = cr_rets[majors].dropna(how="all")

    # Multi-asset: six sector indices + four crypto majors on common calendar dates.
    multi_df = pd.concat([sector_df[SECTOR_NAMES[:6]], crypto_df[majors[:4]]], axis=1, join="inner").dropna(how="any")

    out_sets = {
        "equity_sectors": {
            "title": "Equity sector indices (synthetic)",
            "frame": sector_df.iloc[-N_RISK_DAYS:].dropna(),
            "periods_per_year": 252,
            "note": "Equal-weight returns of 8 synthetic sector groups (30 synthetic stocks each). Not real market data.",
        },
        "crypto_majors": {
            "title": "Crypto majors — 10 synthetic pairs",
            "frame": crypto_df.iloc[-N_RISK_DAYS:].dropna(),
            "periods_per_year": 365,
            "note": "Daily returns of 10 synthetic crypto pairs (365-day year). Not real market data.",
        },
        "multi_asset": {
            "title": "Multi-asset — 6 sectors + 4 crypto pairs (synthetic)",
            "frame": multi_df.iloc[-N_RISK_DAYS:].dropna(),
            "periods_per_year": 252,
            "note": "Six synthetic equity sector indices plus four synthetic crypto pairs. Not real market data.",
        },
    }
    result: dict[str, dict] = {}
    for sid, info in out_sets.items():
        frame = info["frame"].astype(float)
        frame.index = pd.to_datetime(frame.index)
        frame.index.name = "date"
        frame = frame.dropna(axis=1, how="any")
        result[sid] = {
            "id": sid,
            "title": info["title"],
            "assets": [str(c) for c in frame.columns],
            "dates": [pd.Timestamp(d).date().isoformat() for d in frame.index],
            "returns": {str(c): [round(float(v), 6) for v in frame[c].to_numpy()] for c in frame.columns},
            "periods_per_year": info["periods_per_year"],
            "start": pd.Timestamp(frame.index[0]).date().isoformat(),
            "end": pd.Timestamp(frame.index[-1]).date().isoformat(),
            "n_obs": int(len(frame)),
            "note": info["note"],
        }
    return result


def build_risk_payloads(sets: dict[str, dict]) -> dict:
    index = {"methods": RISK_METHODS, "alphas": RISK_ALPHAS, "bounds": list(RISK_BOUNDS), "sets": [], "files": {}}
    for sid, s in sets.items():
        frame = pd.DataFrame(s["returns"], index=pd.to_datetime(s["dates"]))[s["assets"]]
        ppy = float(s["periods_per_year"])
        index["sets"].append(
            {
                "id": sid,
                "title": s["title"],
                "assets": s["assets"],
                "start": s["start"],
                "end": s["end"],
                "n_obs": s["n_obs"],
                "periods_per_year": s["periods_per_year"],
                "note": s["note"],
            }
        )
        index["files"][sid] = {}
        for method in RISK_METHODS:
            for alpha in RISK_ALPHAS:
                t0 = time.time()
                payload = risk_analysis(
                    frame, method, alpha=float(alpha), bounds=RISK_BOUNDS, periods_per_year=ppy, include_heatmap=True
                )
                payload["config"]["returns_set"] = sid
                payload["returns_set"] = sid
                payload["title"] = s["title"]
                key = f"{sid}__{method}__{int(round(alpha * 100))}"
                write_json(WEB_OUT / "risk" / f"{key}.json", payload)
                index["files"][sid].setdefault(method, {})[str(alpha)] = f"risk/{key}.json"
                print(f"[export] risk {key} in {time.time() - t0:.1f}s", flush=True)
    return index


# ---------------------------------------------------------------------------
# Leakage status + manifest summary
# ---------------------------------------------------------------------------

def run_leakage_status() -> list[dict]:
    """Run the leakage suite (if present) and map outcomes to the six mandatory checks."""
    status = {tid: "not run" for tid, _, _ in LEAKAGE_TESTS}
    details = {tid: "" for tid, _, _ in LEAKAGE_TESTS}
    suite = ROOT / "tests" / "leakage"
    if suite.exists():
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    str(suite),
                    "-v",
                    "-rA",
                    "--tb=no",
                    "-p",
                    "no:cacheprovider",
                    "-o",
                    "addopts=",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=900,
            )
            outcomes: dict[str, dict[str, bool]] = {}
            for line in proc.stdout.splitlines():
                s = line.strip()
                # short summary lines: "PASSED tests/leakage/test_x.py::test_y" (forward or back slashes)
                m = re.match(r"^(PASSED|FAILED|ERROR)\s+tests[\\/]leakage[\\/]test_([a-z_]+)\.py::(\S+)", s)
                if m:
                    outcome, fid, test = m.groups()
                else:
                    m = re.search(r"tests[\\/]leakage[\\/]test_([a-z_]+)\.py::(\S+)\s+(PASSED|FAILED|ERROR)", s)
                    if not m:
                        continue
                    fid, test, outcome = m.groups()
                outcomes.setdefault(fid, {})[test] = outcome == "PASSED"
            for tid, _, _ in LEAKAGE_TESTS:
                if tid in outcomes and outcomes[tid]:
                    ok = all(outcomes[tid].values())
                    status[tid] = "pass" if ok else "fail"
                    details[tid] = f"{sum(outcomes[tid].values())}/{len(outcomes[tid])} tests passed"
                elif proc.returncode not in (0, 5):
                    status[tid] = "fail"
                    details[tid] = "pytest error"
                else:
                    status[tid] = "missing"
                    details[tid] = "no tests found in this file"
            out = {
                "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "pytest_returncode": proc.returncode,
                "all_passed": bool(proc.returncode == 0 and all(status[t] == "pass" for t, _, _ in LEAKAGE_TESTS)),
                "checks": [
                    {"id": tid, "name": name, "description": desc, "status": status[tid], "detail": details[tid]}
                    for tid, name, desc in LEAKAGE_TESTS
                ],
            }
            write_json(ARTIFACTS_DIR / "leakage_status.json", out)
            return out["checks"]
        except Exception as exc:  # noqa: BLE001
            for tid, _, _ in LEAKAGE_TESTS:
                status[tid] = "error"
                details[tid] = str(exc)[:120]
    return [
        {"id": tid, "name": name, "description": desc, "status": status[tid], "detail": details[tid]}
        for tid, name, desc in LEAKAGE_TESTS
    ]


def build_manifest_summary() -> dict:
    path = DATA_DIR / "manifest.yaml"
    if not path.exists():
        return {"datasets": [], "register": [], "non_kaggle_register": []}
    with open(path, encoding="utf-8") as fh:
        m = yaml.safe_load(fh) or {}
    datasets = []
    for name, e in (m.get("datasets") or {}).items():
        datasets.append(
            {
                "name": name,
                "source": e.get("source"),
                "licence": e.get("licence"),
                "rows": e.get("rows"),
                "bytes": e.get("bytes"),
                "synthetic": bool(e.get("synthetic", False)),
                "sha256": str(e.get("sha256", ""))[:16] + "…",
                "sha256_full": e.get("sha256"),
                "coverage": e.get("coverage") or {},
                "admission": e.get("admission") or {},
                "notes": e.get("notes", ""),
            }
        )
    return {
        "generated_at": m.get("generated_at"),
        "notes": m.get("notes", ""),
        "datasets": datasets,
        "register": m.get("register", []),
        "non_kaggle_register": m.get("non_kaggle_register", []),
    }


REAL_DIRS = {"equities": "real_eq", "crypto": "real_cm"}


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _real_market(market: str) -> dict | None:
    """Aggregates of one real-data campaign (artifacts/real_eq or artifacts/real_cm). No data rows."""
    base = ARTIFACTS_DIR / REAL_DIRS[market]
    summ, hyp, hold, lad, diag = (
        _read(base / f"{n}.json") for n in ("campaign_summary", "hypotheses", "holdout", "ladder", "diagnostics")
    )
    info = (summ.get("markets") or {}).get(market)
    if not info:
        return None
    ladder = []
    for model, by_seed in ((lad.get("markets") or {}).get(market) or {}).items():
        cell = by_seed.get("42") or {}
        ladder.append({
            "model": model,
            "path": [p["sharpe"] for p in cell.get("path") or []],
            "shapley": (cell.get("decomposition") or {}).get("shapley"),
        })
    h1 = (hyp.get("H1") or {}).get(market) or {}
    gate = (hyp.get("verdict_gate") or {}).get(market) or {}
    hc = (hold.get("markets") or {}).get(market) or {}
    proto = summ.get("protocol") or {}
    return {
        "market": info,
        "trials": proto.get("trials_logged"),
        "prior_trials": proto.get("prior_trials_counted", 0),
        "ladder_seed42": ladder,
        "H1": {k: h1.get(k) for k in ("gap", "ci_low", "ci_high", "rejected", "lightgbm_net_sharpe", "ridge_net_sharpe")},
        "H2": {
            m: {k: v.get(k) for k in ("mean_inflation", "ci_low", "ci_high", "rejected", "inflation_significant")}
            for m, v in ((hyp.get("H2") or {}).get(market) or {}).items() if isinstance(v, dict)
        },
        "gate": {
            "passed": (gate.get("gate") or {}).get("passed"),
            "best_honest_model": gate.get("best_honest_model"),
            "honest_net_sharpe_mean": gate.get("honest_net_sharpe_mean"),
            "honest_net_sharpe_by_model_mean": gate.get("honest_net_sharpe_by_model_mean"),
            "dsr": (gate.get("dsr") or {}).get("dsr"),
            "n_trials": gate.get("n_trials"),
            "spa_p_consistent": gate.get("spa_p_consistent"),
        },
        "holdout": {
            "start": hc.get("start"), "end": hc.get("end"), "best_model": hc.get("best_model"),
            "opened_once": hc.get("opened_once", True), "reopened_reason": hc.get("reopened_reason"),
            "models": {m: {k: v.get(k) for k in ("net_sharpe", "gross_sharpe", "cagr", "max_drawdown")} for m, v in (hc.get("models") or {}).items()},
        },
        "diagnostics": (diag.get("markets") or {}).get(market),
    }


def _real_elliptic() -> dict | None:
    """H3 on the real Elliptic graph: aggregate metrics only (CC BY-NC-ND 4.0, no rows)."""
    base = ARTIFACTS_DIR / "real_elliptic"
    met, h3 = _read(base / "btcx_metrics.json"), _read(base / "hypotheses.json").get("H3")
    if not met or not h3:
        return None
    return {"leaderboard": met.get("leaderboard"), "per_step": met.get("per_step"), "H3": h3}


def real_data_summary() -> dict | None:
    """Aggregates of every study run on real public data. No data rows."""
    markets = {m: r for m in REAL_DIRS if (r := _real_market(m))}
    cm = ARTIFACTS_DIR / "real_cm"
    h4, surv = _read(cm / "h4_real.json"), _read(cm / "sp500_survivorship.json")
    rep = _read(cm / "data_report.json").get("crypto_panel") or {}
    cov = _read(ARTIFACTS_DIR / "real" / "equities_coverage.json")
    elliptic = _real_elliptic()
    if not any((markets, h4, surv, elliptic)):
        return None
    if "crypto" in markets:
        markets["crypto"]["universe"] = {k: rep.get(k) for k in ("top_n", "n_ever_members", "n_members_last_date", "ended_before_last_date", "selection")}
    if "equities" in markets:
        markets["equities"]["data"] = {k: v for k, v in cov.items() if k != "excluded"}
    return {
        "attribution": "Crypto and BTC: Coin Metrics, Inc. community data, CC BY-NC 4.0. S&P 500 membership: fja05680/sp500. "
        "Equity prices: Yahoo Finance and Kaggle borismarjanovic. Factors: Kenneth R. French Data Library. "
        "Transaction graph: Elliptic, CC BY-NC-ND 4.0, aggregate metrics only.",
        "markets": markets,
        "elliptic": elliptic,
        "H4": {k: h4.get(k) for k in ("data", "design", "dm_statistic", "p_value", "oos_r2_vs_naive", "rejected", "error_reduction_significant", "verdict", "robustness_drift_trend", "robustness_oos_from_2016")} if h4 else None,
        "sp500_survivorship": surv or None,
        "authenticity": _read(ROOT / "reports" / "data_authenticity.json") or None,
    }


def main() -> None:
    t0 = time.time()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    if WEB_OUT.exists():
        shutil.rmtree(WEB_OUT)
    WEB_OUT.mkdir(parents=True, exist_ok=True)

    campaign = load_json(ARTIFACTS_DIR / "campaign_summary.json", {}) or {}
    hypotheses = load_json(ARTIFACTS_DIR / "hypotheses.json", {}) or {}
    holdout = load_json(ARTIFACTS_DIR / "holdout.json", {}) or {}
    btcx = load_json(ARTIFACTS_DIR / "btcx_metrics.json", {}) or {}
    readings = load_json(ARTIFACTS_DIR / "readings.json", {}) or {}
    example = load_json(DATA_DIR / "processed" / "example_graph.json", {}) or {}
    commit = git_commit() or campaign.get("git_commit")

    # --- runs (public, compact) + summary index ---
    runs_dir = ARTIFACTS_DIR / "runs"
    run_rows: list[dict] = []
    n_runs = 0
    if runs_dir.exists():
        for p in sorted(runs_dir.glob("*.json")):
            rec = load_json(p)
            if not rec:
                continue
            rid = rec["run_id"].replace(".json", "")
            write_json(WEB_OUT / "runs" / f"{rid}.json", rec)
            m = rec["metrics"]
            run_rows.append(
                {
                    "run_id": rid,
                    "config": rec["config"],
                    "net_sharpe": m["net_sharpe"],
                    "gross_sharpe": m["gross_sharpe"],
                    "cagr": m["cagr"],
                    "max_drawdown": m["max_drawdown"],
                    "cvar_95": m["cvar_95"],
                    "dsr": rec.get("dsr", {}).get("dsr"),
                    "dsr_pass": rec.get("dsr", {}).get("pass"),
                }
            )
            n_runs += 1
    run_rows.sort(key=lambda r: (r["config"]["universe"], r["config"]["model"], r["config"]["splitter"], r["config"]["cost_bps"], r["config"]["seed"]))

    # --- Risk Studio (returns sets + payloads) ---
    print("[export] building returns sets and risk payloads ...", flush=True)
    returns_sets = build_returns_sets()
    for sid, s in returns_sets.items():
        write_json(WEB_OUT / "returns" / f"{sid}.json", s)
    risk_index = build_risk_payloads(returns_sets)
    risk_index["returns_files"] = {sid: f"returns/{sid}.json" for sid in returns_sets}
    write_json(WEB_OUT / "risk" / "index.json", risk_index)

    # --- BTC-X metrics, example graph, readings, hypotheses, holdout, manifest ---
    if btcx:
        write_json(WEB_OUT / "btcx_metrics.json", btcx)
    if example:
        write_json(WEB_OUT / "example_graph.json", example)
    if readings:
        write_json(WEB_OUT / "readings.json", readings)
    hyp_public = dict(hypotheses) if hypotheses else {}
    write_json(WEB_OUT / "hypotheses.json", hyp_public)
    if holdout:
        write_json(WEB_OUT / "holdout.json", holdout)
    manifest_summary = build_manifest_summary()
    write_json(WEB_OUT / "manifest_summary.json", manifest_summary)

    # --- leakage suite status ---
    print("[export] running leakage suite for the status record ...", flush=True)
    leakage = run_leakage_status()

    # --- index ---
    h1 = (hypotheses or {}).get("H1", {})
    h2 = (hypotheses or {}).get("H2", {})
    h3 = (hypotheses or {}).get("H3", {})
    h4 = (hypotheses or {}).get("H4", {})
    hyp_summary = {
        "H1": {
            "rejected_any_market": h1.get("rejected_any_market"),
            "equities": {k: h1.get("equities", {}).get(k) for k in ("gap", "ci_low", "ci_high", "rejected", "direction")},
            "crypto": {k: h1.get("crypto", {}).get(k) for k in ("gap", "ci_low", "ci_high", "rejected", "direction")},
        },
        "H2": {
            "equities": (h2.get("equities", {}) or {}).get("summary"),
            "crypto": (h2.get("crypto", {}) or {}).get("summary"),
            "rejected_any_market_lightgbm": h2.get("rejected_any_market_lightgbm"),
            "inflation_all_markets_lightgbm": h2.get("inflation_all_markets_lightgbm"),
        },
        "H3": {
            "rejected": h3.get("rejected"),
            "gap_mean": h3.get("post_drift", {}).get("gap_mean"),
            "ci_low": h3.get("post_drift", {}).get("ci_low"),
            "ci_high": h3.get("post_drift", {}).get("ci_high"),
        },
        "H4": {
            "rejected": h4.get("rejected"),
            "error_reduction_significant": h4.get("error_reduction_significant"),
            "dm_statistic": h4.get("dm_statistic"),
            "p_value": h4.get("p_value"),
        },
        "verdict_gate": (hypotheses or {}).get("verdict_gate", {}),
    }

    index = {
        "real_data": real_data_summary(),
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": commit,
        "disclaimer": DISCLAIMER,
        "data_note": (
            "Synthetic demo data. The public demo shows precomputed runs on synthetic panels; it is not a backtest on real market data."
            if campaign.get("data", "synthetic") == "synthetic"
            else "Precomputed runs on real-data panels (research and education only)."
        ),
        "protocol": campaign.get("protocol", {}),
        "markets": campaign.get("markets", {}),
        "runs": run_rows,
        "n_runs": n_runs,
        "risk": {
            "sets": risk_index["sets"],
            "methods": risk_index["methods"],
            "alphas": risk_index["alphas"],
            "bounds": risk_index["bounds"],
        },
        "leakage_tests": leakage,
        "hypotheses_summary": hyp_summary,
        "btcx_summary": {
            "leaderboard": [
                {k: row.get(k) for k in ("rank", "model", "family", "f1_illicit", "pr_auc_illicit", "recall_at_top_k", "f1_post_drift")}
                for row in (btcx or {}).get("leaderboard", [])
            ],
            "h3": hyp_summary["H3"],
            "graph": (btcx or {}).get("graph"),
        },
        "has_btcx": bool(btcx),
        "has_readings": bool(readings),
    }
    write_json(WEB_OUT / "index.json", index)

    # --- mirror to the Next.js public folder ---
    if WEB_MIRROR.exists():
        shutil.rmtree(WEB_MIRROR)
    WEB_MIRROR.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WEB_OUT, WEB_MIRROR)
    total = sum(f.stat().st_size for f in WEB_OUT.rglob("*") if f.is_file())
    print(f"[export] done: {n_runs} runs, web data = {total / 1e6:.2f} MB ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
