#!/usr/bin/env python
"""MineAI readings A-D and H4 (difficulty forecast, Diebold-Mariano).

Usage:  python scripts/run_mine.py

Readings A-B: miner revenue per TH/s per day, break-even tariffs and halving scenario at the
guide's base assumptions ($47.4k, 134.68 T, 55% vol, lognormal price, difficulty model
1% + 0.35 x last price return + N(0, 3%), fees 1.1%, pool fee 1%, -10% difficulty at the
halving). Reading C: best of 100 skill-free strategies. Reading D: random forest on a
random walk with 20-step overlapping labels, 8 seeds, shuffled K-fold vs chronological
vs purged. H4: rolling out-of-sample difficulty forecast, Diebold-Mariano.

All numbers are simulated / synthetic. Research and education only. Not financial advice.
No live trading or mining.
"""

from __future__ import annotations

import json
import math
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import KFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR  # noqa: E402
from quantai.mine.h4 import h4_test  # noqa: E402
from quantai.mine.rigs import get_rig  # noqa: E402
from quantai.mine.simulator import (  # noqa: E402
    breakeven_tariff,
    miner_margin,
    revenue_per_ths_day,
    simulate_miner,
)
from quantai.validate.bootstrap import mean_ci  # noqa: E402
from quantai.validate.dsr import expected_max_sharpe  # noqa: E402
from quantai.validate.purge import PurgedWalkForward  # noqa: E402

BASE_PRICE = 47_400.0
BASE_DIFFICULTY = 134.68e12
BASE_TARIFF = 0.06
RIG_IDS = ["s19j_pro", "s21_pro", "s21_xp"]
RIG_NAMES = {"s19j_pro": "Antminer S19j Pro", "s21_pro": "Antminer S21 Pro", "s21_xp": "Antminer S21 XP"}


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


# ---------------------------------------------------------------------------
# Readings A-B: miner margin, break-even tariff, halving, loss probability
# ---------------------------------------------------------------------------

def readings_ab() -> dict:
    rev = revenue_per_ths_day(BASE_PRICE, BASE_DIFFICULTY)
    breakeven = {r: breakeven_tariff(BASE_PRICE, BASE_DIFFICULTY, r) for r in RIG_IDS}
    margins = {r: miner_margin(BASE_PRICE, BASE_DIFFICULTY, BASE_TARIFF, r) for r in RIG_IDS}
    base_sims: dict[str, dict] = {}
    for r in RIG_IDS:
        sim = simulate_miner(
            price=BASE_PRICE,
            difficulty=BASE_DIFFICULTY,
            tariff=BASE_TARIFF,
            rig=r,
            n_paths=2000,
            horizon_months=24,
            seed=42,
        )
        base_sims[r] = {
            "assumptions": sim["assumptions"],
            "margin": sim["margin"],
            "breakeven": sim["breakeven"],
            "loss_probability": sim["loss_probability"],
            "prob_loss_first_month": sim["prob_loss_first_month"],
            "prob_loss_final_month": sim["prob_loss_final_month"],
            "halving": sim["halving"],
            "months": sim["months"],
            "quantiles": sim["quantiles"],
            "breakeven_by_rig": sim["breakeven_by_rig"],
            "note": sim["note"],
        }
    tariffs = [round(float(x), 3) for x in np.linspace(0.02, 0.14, 13)]
    grid: dict[str, list[dict]] = {}
    for r in RIG_IDS:
        rows = []
        for t in tariffs:
            sim = simulate_miner(
                price=BASE_PRICE,
                difficulty=BASE_DIFFICULTY,
                tariff=t,
                rig=r,
                n_paths=1000,
                horizon_months=24,
                seed=42,
            )
            q = sim["quantiles"]
            rows.append(
                {
                    "tariff": t,
                    "loss_probability": sim["loss_probability"],
                    "p10_end": float(q["p10"][-1]),
                    "p50_end": float(q["p50"][-1]),
                    "p90_end": float(q["p90"][-1]),
                }
            )
        grid[r] = rows
    return {
        "base": {"price": BASE_PRICE, "difficulty": BASE_DIFFICULTY, "tariff": BASE_TARIFF},
        "revenue_per_ths_day": rev,
        "breakeven": breakeven,
        "margins_at_base": margins,
        "simulation_base": base_sims,
        "tariff_grid": {"tariffs": tariffs, "by_rig": grid},
        "rigs": [
            {
                "id": rid,
                "name": RIG_NAMES.get(rid, rid),
                "hashrate_ths": float(get_rig(rid)["hashrate_ths"]),
                "efficiency_j_th": float(get_rig(rid)["efficiency_j_th"]),
            }
            for rid in RIG_IDS
        ],
        "reading_text": (
            f"At ${BASE_PRICE / 1000:.1f}k and {BASE_DIFFICULTY / 1e12:.2f} T, revenue is about "
            f"${rev:.3f} per TH/s per day. Break-even tariffs: ${breakeven['s19j_pro']:.3f} (S19j Pro), "
            f"${breakeven['s21_pro']:.3f} (S21 Pro), ${breakeven['s21_xp']:.3f} (S21 XP) per kWh, "
            "before hardware, cooling and labour."
        ),
    }


# ---------------------------------------------------------------------------
# Reading C: best of 100 skill-free strategies
# ---------------------------------------------------------------------------

def reading_c(T_days: int = 1161, n_strategies: int = 100, n_reps: int = 500, seed: int = 42) -> dict:
    rng = np.random.default_rng(seed)
    sr_std_per_period = 1.0 / math.sqrt(T_days)
    analytical = expected_max_sharpe(sr_std_per_period, n_strategies) * math.sqrt(252.0)
    maxima = np.empty(n_reps)
    for rep in range(n_reps):
        # 100 strategies with zero true skill: daily returns ~ N(0, 1/T) so per-period SR has std 1/sqrt(T).
        r = rng.standard_normal((n_strategies, T_days)) / math.sqrt(T_days)
        mu = r.mean(axis=1)
        sd = r.std(axis=1, ddof=1)
        maxima[rep] = float(np.max(mu / sd) * math.sqrt(252.0))
    return {
        "n_strategies": n_strategies,
        "T_days": T_days,
        "n_replications": n_reps,
        "seed": seed,
        "analytical_expected_max_sharpe": analytical,
        "mc_mean_max_sharpe": float(maxima.mean()),
        "mc_median_max_sharpe": float(np.median(maxima)),
        "mc_p05": float(np.quantile(maxima, 0.05)),
        "mc_p95": float(np.quantile(maxima, 0.95)),
        "share_reps_max_above_1": float(np.mean(maxima >= 1.0)),
        "share_reps_max_above_analytical": float(np.mean(maxima >= analytical)),
        "note": (
            "Zero-skill strategies: daily returns are iid normal with zero mean; the best annualised "
            "Sharpe of 100 tries is large by luck alone. This is why DSR deflates by the number of trials."
        ),
    }


# ---------------------------------------------------------------------------
# Reading D: random forest on a random walk with 20-step overlapping labels
# ---------------------------------------------------------------------------

def _noise_frame(seed: int, T: int = 1500, horizon: int = 20) -> pd.DataFrame:
    rng = np.random.default_rng(1000 + seed)
    r = rng.normal(0.0, 0.01, T)
    ret = pd.Series(r)
    logp = np.cumsum(r)
    close = np.exp(logp)
    feats = pd.DataFrame(
        {
            "r1": ret.shift(1),
            "r2": ret.shift(2),
            "r3": ret.shift(3),
            "r5": ret.rolling(5).sum().shift(1),
            "r10": ret.rolling(10).sum().shift(1),
            "r20": ret.rolling(20).sum().shift(1),
            "vol20": ret.rolling(20).std().shift(1),
            "range10": (ret.rolling(10).max() - ret.rolling(10).min()).shift(1),
        }
    )
    fwd = pd.Series(close).shift(-horizon) / pd.Series(close) - 1.0
    y = (fwd > 0).astype(float)
    y[fwd.isna()] = np.nan
    df = feats.copy()
    df["y"] = y
    df["t"] = np.arange(T)
    return df.dropna().reset_index(drop=True)


def reading_d(seeds: list[int] | None = None, T: int = 1500, horizon: int = 20, n_folds: int = 5) -> dict:
    seeds = seeds or list(range(8))
    rows = []
    for seed in seeds:
        df = _noise_frame(seed, T=T, horizon=horizon)
        X = df.drop(columns=["y", "t"]).to_numpy()
        y = df["y"].to_numpy().astype(int)
        t = df["t"].to_numpy()

        def fit_eval(
            train_mask: np.ndarray, test_mask: np.ndarray, X: np.ndarray = X, y: np.ndarray = y, seed: int = seed
        ) -> float:
            if len(np.unique(y[test_mask])) < 2 or len(np.unique(y[train_mask])) < 2:
                return float("nan")
            clf = RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                min_samples_leaf=20,
                random_state=seed,
                n_jobs=-1,
            )
            clf.fit(X[train_mask], y[train_mask])
            prob = clf.predict_proba(X[test_mask])[:, 1]
            return float(roc_auc_score(y[test_mask], prob))

        # (a) shuffled K-fold (leaks through overlapping labels in pure noise)
        kf = KFold(n_splits=n_folds, shuffle=True, random_state=seed)
        shuffled = []
        for tr, te in kf.split(X):
            m_tr = np.zeros(len(df), dtype=bool)
            m_tr[tr] = True
            m_te = np.zeros(len(df), dtype=bool)
            m_te[te] = True
            shuffled.append(fit_eval(m_tr, m_te))
        # (b) chronological expanding blocks, no purge; (c) same blocks with purge + embargo
        T_valid = len(df)
        bounds = np.linspace(int(0.2 * T_valid), T_valid, n_folds + 1).astype(int)
        pwf = PurgedWalkForward(n_folds=n_folds, embargo_frac=0.01, label_horizon=horizon, min_train_frac=0.2)
        pfolds = pwf.split(T_valid)
        chrono, purged = [], []
        for k in range(n_folds):
            a, b = int(bounds[k]), int(bounds[k + 1])
            m_te = (t >= a) & (t < b)
            chrono.append(fit_eval(t < a, m_te))
            f = pfolds[k]
            purged.append(fit_eval(np.isin(t, f.train), m_te))
        rows.append(
            {
                "seed": int(seed),
                "shuffled_kfold_auc": float(np.nanmean(shuffled)),
                "chronological_auc": float(np.nanmean(chrono)),
                "purged_auc": float(np.nanmean(purged)),
            }
        )
    arr = pd.DataFrame(rows)
    summary = {}
    for col in ("shuffled_kfold_auc", "chronological_auc", "purged_auc"):
        ci = mean_ci(arr[col].to_numpy(dtype=float))
        summary[col] = {"mean": ci["mean"], "ci_low": ci["ci_low"], "ci_high": ci["ci_high"]}
    delta = arr["purged_auc"] - arr["chronological_auc"]
    dci = mean_ci(delta.to_numpy(dtype=float))
    return {
        "design": {
            "model": "random forest (200 trees, max depth 8)",
            "data": "random walk (pure noise), 8 seeds, 1500 days",
            "features": "8 lagged-return / volatility features, causal",
            "label": f"sign of the next {horizon}-day return (overlapping {horizon}-step labels)",
            "metric": "out-of-fold ROC AUC (0.5 = no skill)",
            "splits": "shuffled 5-fold vs chronological expanding blocks vs same blocks with purge + 1% embargo",
        },
        "per_seed": rows,
        "summary": summary,
        "purged_minus_chronological": {"mean": dci["mean"], "ci_low": dci["ci_low"], "ci_high": dci["ci_high"]},
        "n_seeds": len(rows),
        "reading_text": (
            f"Shuffled K-fold reports strong skill in pure noise (mean AUC {summary['shuffled_kfold_auc']['mean']:.3f}); "
            f"chronological splits do not ({summary['chronological_auc']['mean']:.3f}). "
            f"Purging added no visible gain ({summary['purged_auc']['mean']:.3f} vs {summary['chronological_auc']['mean']:.3f})."
        ),
        "note": "Synthetic random-walk experiment. No market data are used.",
    }


# ---------------------------------------------------------------------------
# H4: price-driven difficulty forecast vs naive trend, Diebold-Mariano
# ---------------------------------------------------------------------------

def h4_difficulty_forecast() -> dict:
    """H4 on the synthetic monthly series (the demo; the real-data test is scripts/run_real_study.py)."""
    path = DATA_DIR / "raw" / "synthetic" / "btc_monthly.parquet"
    df = pd.read_parquet(path).sort_values("month").reset_index(drop=True)
    df["month"] = pd.to_datetime(df["month"])
    return h4_test(
        df,
        data="synthetic BTC monthly series (120 months; difficulty change = 1% + 0.35 x previous-month price return + N(0, 3%))",
        data_note="SYNTHETIC. The generator builds difficulty from the lagged price return, so this run checks the "
        "test machinery, not the hypothesis. The real-data test uses Coin Metrics BTC data (scripts/run_real_study.py).",
    )


def main() -> None:
    t0 = time.time()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    ab = readings_ab()
    campaign = ARTIFACTS_DIR / "campaign_summary.json"
    T_days = 1161
    if campaign.exists():
        try:
            cs = json.loads(campaign.read_text(encoding="utf-8"))
            T_days = int(cs["markets"]["equities"]["eval_days"])
        except Exception:  # noqa: BLE001
            pass
    rc = reading_c(T_days=T_days)
    rd = reading_d()
    h4 = h4_difficulty_forecast()
    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "data_note": "Simulated / synthetic. Scenario analysis, not forecasts or backtest results.",
        "disclaimer": "Research and education only. Not financial advice. No live trading or mining.",
        "readings_ab": ab,
        "reading_c": rc,
        "reading_d": rd,
        "h4": h4,
    }
    (ARTIFACTS_DIR / "readings.json").write_text(
        json.dumps(native(out), indent=1, allow_nan=False), encoding="utf-8"
    )
    hyp_path = ARTIFACTS_DIR / "hypotheses.json"
    hyp = json.loads(hyp_path.read_text(encoding="utf-8")) if hyp_path.exists() else {}
    h4_public = {k: v for k, v in h4.items() if k != "series"}
    h4_public["series_tail"] = h4["series"][-6:]
    hyp["H4"] = h4_public
    hyp["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    hyp_path.write_text(json.dumps(native(hyp), indent=1, allow_nan=False), encoding="utf-8")
    print(
        f"[mine] A-B: rev/TH/day=${ab['revenue_per_ths_day']:.5f} breakeven={ {k: round(v, 4) for k, v in ab['breakeven'].items()} } "
        f"loss_prob(s21_pro @0.06)={ab['simulation_base']['s21_pro']['loss_probability']:.3f}",
        flush=True,
    )
    print(
        f"[mine] C: analytical best of 100 zero-skill = {rc['analytical_expected_max_sharpe']:.2f}, "
        f"MC mean {rc['mc_mean_max_sharpe']:.2f}",
        flush=True,
    )
    print(f"[mine] D: {rd['reading_text']}", flush=True)
    print(f"[mine] H4: DM stat={h4['dm_statistic']:.2f} p={h4['p_value']:.4f} rejected={h4['rejected']} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
