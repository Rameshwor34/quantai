#!/usr/bin/env python
"""Build the paper-style report (reports/paper.md) and its figures from artifacts.

Usage:  python scripts/build_report.py

Reads artifacts/*.json (+ data/manifest.yaml) written by run_campaign.py, run_btcx.py, run_mine.py
and export_web_data.py. Writes reports/paper.md and reports/figures/*.png. One command rebuilds
every figure. Synthetic demo data: all numbers are labelled SYNTHETIC.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.config import ARTIFACTS_DIR, DATA_DIR, DISCLAIMER  # noqa: E402
from quantai.mine.rigs import list_rigs  # noqa: E402
from quantai.mine.simulator import miner_margin  # noqa: E402

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
MARKETS = ["equities", "crypto"]
MODELS = ["buy_and_hold", "one_over_n", "momentum", "ridge", "lightgbm", "lstm"]
MODEL_LABEL = {
    "buy_and_hold": "Buy & hold",
    "one_over_n": "1/N",
    "momentum": "12–1 momentum",
    "ridge": "Ridge",
    "lightgbm": "LightGBM",
    "lstm": "LSTM",
}

REFERENCES = [
    "White (2000). A reality check for data snooping. Econometrica 68(5). — data-snooping test",
    "Hansen (2005). A test for superior predictive ability. J. Bus. Econ. Stat. 23(4). — SPA gate",
    "Harvey, Liu, Zhu (2016). …and the cross-section of expected returns. Rev. Fin. Stud. 29(1). — multiple testing",
    "Kapoor, Narayanan (2023). Leakage and the reproducibility crisis in ML-based science. Patterns 4(9). — leak taxonomy",
    "Gu, Kelly, Xiu (2020). Empirical asset pricing via machine learning. Rev. Fin. Stud. 33(5). — ML protocol",
    "Fischer, Krauss (2018). Deep learning with LSTM for financial market predictions. Eur. J. Oper. Res. 270(2). — LSTM baseline",
    "Ke et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. NeurIPS. — main model",
    "Grinsztajn, Oyallon, Varoquaux (2022). Why do tree-based models still outperform deep learning on tabular data? NeurIPS. — model choice",
    "DeMiguel, Garlappi, Uppal (2009). Optimal versus naive diversification. Rev. Fin. Stud. 22(5). — 1/N baseline",
    "Ledoit, Wolf (2017). Nonlinear shrinkage of the covariance matrix for portfolio selection. Rev. Fin. Stud. 30(12). — covariance",
    "Rockafellar, Uryasev (2002). Conditional value-at-risk for general loss distributions. J. Bank. Fin. 26(7). — CVaR",
    "Novy-Marx, Velikov (2016). A taxonomy of anomalies and their trading costs. Rev. Fin. Stud. 29(1). — cost model",
    "Liu, Tsyvinski, Wu (2022). Common risk factors in cryptocurrency. J. Finance 77(2). — crypto factors",
    "Makarov, Schoar (2020). Trading and arbitrage in cryptocurrency markets. J. Fin. Econ. 135(2). — venue frictions",
    "Elmougy, Liu (2023). Demystifying fraudulent transactions and illicit nodes in the Bitcoin network. ACM KDD. — Elliptic++",
    "Pareja et al. (2020). EvolveGCN: evolving graph convolutional networks for dynamic graphs. AAAI. — temporal GNN",
    "Kipf, Welling (2017). Semi-supervised classification with graph convolutional networks. ICLR. — GCN",
    "Prat, Walter (2021). An equilibrium model of the market for Bitcoin mining. J. Polit. Econ. 129(8). — mining entry",
    "Cong, He, Li (2021). Decentralized mining in centralized pools. Rev. Fin. Stud. 34(3). — pool risk",
    "Stoll, Klaaßen, Gallersdörfer (2019). The carbon footprint of Bitcoin. Joule 3(7). — energy panel",
]

THREATS = [
    ("Survivorship", "Failed firms and delisted coins vanish", "Point-in-time membership; coverage %; negative control (survivors-only cell)."),
    ("Look-ahead", "Revised or same-bar data enters features", "Truncation test; one-bar delay; z-scores/label winsorisation fit on training rows only."),
    ("Selection bias", "Many runs, best one reported", "Append-only hash-chained trial log; DSR and SPA count every configuration tried."),
    ("Regime dependence", "One bull market explains the result", "Yearly breakdown; high and low volatility periods (§4.6, `scripts/run_regimes.py`)."),
    ("Label uncertainty", "Elliptic labels are partial, features anonymised", "Report unknown share; no claims about individuals."),
    ("Vendor error", "Splits, gaps, bad ticks", "Schema checks; split / bad-tick scan; cross-source sample audit when two vendors overlap (§4.7, `scripts/audit_data.py`)."),
]


def load_json(name: str, default=None):
    path = ARTIFACTS_DIR / name
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def f2(x, nd=2) -> str:
    if x is None:
        return "—"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if not np.isfinite(v):
        return "—"
    return f"{v:+.{nd}f}"


def fnum(x, nd=3) -> str:
    if x is None:
        return "—"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if not np.isfinite(v):
        return "—"
    return f"{v:.{nd}f}"


def pct(x, nd=1) -> str:
    if x is None:
        return "—"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if not np.isfinite(v):
        return "—"
    return f"{100 * v:.{nd}f}%"


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def fig_ladder(ladder: dict, out: Path) -> None:
    markets = ladder.get("markets", {})
    fig, axes = plt.subplots(1, len(MARKETS), figsize=(12, 4.2), sharey=False)
    for ax, m in zip(axes, MARKETS, strict=False):
        naive, honest = [], []
        for model in MODELS:
            per_seed = markets.get(m, {}).get(model, {})
            nv, hn = [], []
            for rec in per_seed.values():
                for c in rec.get("cells", []):
                    if c.get("naive"):
                        nv.append(c["sharpe"])
                    if c.get("honest"):
                        hn.append(c["sharpe"])
            naive.append(float(np.mean(nv)) if nv else np.nan)
            honest.append(float(np.mean(hn)) if hn else np.nan)
        x = np.arange(len(MODELS))
        ax.bar(x - 0.2, naive, 0.4, label="Naive (K-fold, survivors, zero cost)", color="#9aa5ad")
        ax.bar(x + 0.2, honest, 0.4, label="Honest (PWF, PIT, costs)", color="#d98c1f")
        ax.axhline(0, color="#333", lw=0.8)
        ax.set_xticks(x)
        ax.set_xticklabels([MODEL_LABEL[k] for k in MODELS], rotation=25, ha="right", fontsize=8)
        ax.set_title(f"{m.capitalize()} — mean net Sharpe over seeds (SYNTHETIC)")
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Net Sharpe (annualised)")
    axes[0].legend(fontsize=7, loc="upper right")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def fig_holdout(holdout: dict, out: Path) -> None:
    markets = holdout.get("markets", {})
    fig, axes = plt.subplots(1, len(MARKETS), figsize=(12, 3.8))
    for ax, m in zip(axes, MARKETS, strict=False):
        h = markets.get(m, {})
        eq = h.get("equity", {})
        dates = [d[:10] for d in eq.get("dates", [])]
        net = eq.get("net", [])
        if dates and net:
            ax.plot(range(len(net)), net, color="#0f766e", lw=1.6)
            step = max(1, len(dates) // 5)
            ax.set_xticks(range(0, len(dates), step))
            ax.set_xticklabels([dates[i] for i in range(0, len(dates), step)], fontsize=7, rotation=20)
        ax.axhline(1.0, color="#555", lw=0.8, ls="--")
        ax.set_title(f"{m.capitalize()} holdout (18 months) — {h.get('best_model', '—')}")
        ax.set_ylabel("Growth of 1 (net)")
        ax.grid(alpha=0.25)
    fig.suptitle("Frozen holdout, opened once (SYNTHETIC data)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def fig_btcx(btcx: dict, out: Path) -> None:
    ps = btcx.get("per_step", {})
    steps = ps.get("steps", [])
    models = ps.get("models", {})
    if not steps or not models:
        return
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for name, rec in models.items():
        ax.plot(steps, rec.get("f1_mean", []), lw=1.6, label=name)
    drift = ps.get("drift_step", 43)
    ax.axvline(drift, color="#b91c1c", ls="--", lw=1)
    ax.text(drift + 0.1, 0.02, f"drift t={drift}", color="#b91c1c", fontsize=8)
    ax.set_xlabel("Time step (test window 35–49)")
    ax.set_ylabel("Illicit F1 (mean over seeds)")
    ax.set_title("BTC-X per-step illicit F1 on the SYNTHETIC Elliptic-like graph")
    ax.legend(fontsize=7, ncol=3)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def fig_mine(out: Path) -> None:
    price, difficulty = 47_400.0, 134.68e12
    tariffs = np.linspace(0.02, 0.14, 25)
    fig, ax = plt.subplots(figsize=(8.5, 4.0))
    for rig in list_rigs():
        margins = [miner_margin(price, difficulty, float(t), rig["id"])["margin_usd_day"] for t in tariffs]
        ax.plot(tariffs, margins, lw=1.6, label=rig["name"])
    ax.axhline(0, color="#333", lw=0.8)
    ax.axvline(0.06, color="#b45309", ls="--", lw=1)
    ax.set_xlabel("Electricity tariff (USD / kWh)")
    ax.set_ylabel("Margin (USD / day)")
    ax.set_title("Miner margin vs tariff at $47.4k and 134.68 T (assumptions, not a forecast)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def fig_regimes(regimes: dict, out: Path) -> None:
    markets = [m for m in MARKETS if m in regimes.get("markets", {})]
    if not markets:
        return
    fig, axes = plt.subplots(1, len(markets), figsize=(12, 3.8), squeeze=False)
    for ax, m in zip(axes[0], markets, strict=False):
        models = regimes["markets"][m]["models"]
        names = [k for k in MODELS if k in models]
        years = sorted({y["year"] for k in names for y in models[k]["years"]})
        grid = np.full((len(names), len(years)), np.nan)
        for i, k in enumerate(names):
            for y in models[k]["years"]:
                if y["sharpe_mean"] is not None:
                    grid[i, years.index(y["year"])] = y["sharpe_mean"]
        lim = float(np.nanmax(np.abs(grid))) if np.isfinite(grid).any() else 1.0
        ax.imshow(grid, cmap="RdYlGn", vmin=-lim, vmax=lim, aspect="auto")
        for i in range(len(names)):
            for j in range(len(years)):
                if np.isfinite(grid[i, j]):
                    ax.text(j, i, f"{grid[i, j]:+.1f}", ha="center", va="center", fontsize=7)
        ax.set_xticks(range(len(years)), [str(y) for y in years], fontsize=8)
        ax.set_yticks(range(len(names)), [MODEL_LABEL[k] for k in names], fontsize=8)
        ax.set_title(f"{m}: net Sharpe by year (honest cell, 3 seeds)", fontsize=9)
    fig.suptitle("Yearly breakdown on SYNTHETIC demo data", fontsize=9)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    summary = load_json("campaign_summary.json", {}) or {}
    hyp = load_json("hypotheses.json", {}) or {}
    ladder = load_json("ladder.json", {}) or {}
    holdout = load_json("holdout.json", {}) or {}
    btcx = load_json("btcx_metrics.json", {}) or {}
    readings = load_json("readings.json", {}) or {}
    leakage = load_json("leakage_status.json", {}) or {}
    regimes = load_json("regimes.json", {}) or {}
    audit = load_json("data_audit.json", {}) or {}
    manifest = {}
    mp = DATA_DIR / "manifest.yaml"
    if mp.exists():
        manifest = yaml.safe_load(mp.read_text(encoding="utf-8")) or {}

    figs = {}
    for name, fn, args in [
        ("fig_ladder.png", fig_ladder, (ladder, FIGURES / "fig_ladder.png")),
        ("fig_holdout.png", fig_holdout, (holdout, FIGURES / "fig_holdout.png")),
        ("fig_btcx.png", fig_btcx, (btcx, FIGURES / "fig_btcx.png")),
        ("fig_mine.png", fig_mine, (FIGURES / "fig_mine.png",)),
        ("fig_regimes.png", fig_regimes, (regimes, FIGURES / "fig_regimes.png")),
    ]:
        try:
            fn(*args)
            figs[name] = (FIGURES / name).exists()
        except Exception as exc:  # noqa: BLE001
            print(f"[report] figure {name} skipped: {exc}", flush=True)
            figs[name] = False

    L: list[str] = []
    add = L.append
    now = datetime.now(UTC).strftime("%Y-%m-%d")
    add("# How much of a machine-learning trading edge survives point-in-time data, purged validation,")
    add("trading costs and multiple-testing correction? An Alpha Survival Ladder audit")
    add("")
    add(f"**Date:** {now} · **Author:** Rameshwor Poudel · **Repo:** Rameshwor34/quantai · **Roadmap:** F7")
    add("")
    add(f"> {DISCLAIMER}")
    add(">")
    add("> **Data note:** every number in this report comes from **SYNTHETIC demo data** built to follow the")
    add("> guide's schema and public counts (not real market data, and no Elliptic rows). Numbers are regenerated")
    add("> by `scripts/build_report.py` from `artifacts/`. Legal: Nepal Rastra Bank prohibits cryptocurrency")
    add("> trading and mining; BTC-X and MineAI are analysis and simulation only.")
    add("")

    # 1. Question + prior work
    add("## 1. Question and prior work")
    add("")
    add("How much of a machine-learning trading edge survives point-in-time data, purged validation, trading")
    add("costs and multiple-testing correction, and does the answer differ between equities and crypto? A negative")
    add("result is a valid, publishable-quality outcome. The contribution is a full 2×2×2 factorial audit (split ×")
    add("universe × costs) with Shapley attribution of the Sharpe loss, positioned against the multiple-testing and")
    add("leakage literature [3–6] and the ML asset-pricing protocol of [5].")
    add("")

    # 2. Data
    add("## 2. Data")
    add("")
    add("Synthetic panels with the guide's timeline: equities 240 names (survivors / delisted / late), 2,700 days,")
    add("252 periods per year; crypto 50 pairs, 2,700 days, 365 periods per year; a synthetic Elliptic-like graph")
    add("(203,769 nodes / 234,355 edges / 49 steps / 23 features, drift at t = 43); 120 synthetic BTC months.")
    add("The last 18 months of each panel are frozen as a holdout and opened once. The real Kaggle register")
    add("(ellipticco/elliptic-data-set CC BY-NC-ND 4.0, point-in-time S&P 500 membership, delisted names, etc.) is")
    add("implemented in `scripts/download_data.py`; raw data never leaves the desktop.")
    add("")
    datasets = manifest.get("datasets") or {}
    if datasets:
        add("| Dataset (local manifest) | Rows | Bytes | Synthetic | SHA-256 (first 16) |")
        add("|---|---:|---:|:---:|---|")
        for name, e in datasets.items():
            add(
                f"| `{name}` | {int(e.get('rows') or 0):,} | {int(e.get('bytes') or 0) / 1e6:.1f} MB | "
                f"{'yes' if e.get('synthetic') else 'no'} | `{str(e.get('sha256', ''))[:16]}…` |"
            )
        add("")

    # 3. Method
    add("## 3. Method")
    add("")
    add("- **Splitters:** purged walk-forward (headline only), 4 folds, embargo = 1% of T, purge of overlapping")
    add("  label windows; random K-fold (optimistic cell); 18-month frozen holdout.")
    add("- **Costs:** `cost_t = Σ|Δw_i|·(fee + half-spread_i + κ·σ_i·√(|Δw_i|·Capital/ADV_i))`; zero-cost cell vs")
    add("  honest cell (5 bps linear + κ = 0.1 impact at US$1bn capital).")
    add("- **Models:** buy-and-hold, 1/N [9], 12–1 momentum, ridge, LightGBM [7], LSTM [6].")
    add("- **Search budget:** every configuration is appended to the hash-chained trial log; DSR and SPA count all.")
    proto = summary.get("protocol", {})
    add(
        f"  Trials logged: **{proto.get('trials_logged', '—')}**; seeds {proto.get('seeds', '—')}; "
        f"label horizon {proto.get('label_horizon_days', '—')} days; honest cost {proto.get('honest_cost_bps', '—')} bps."
    )
    add("- **DSR:** DSR = Φ[(SR − SR*)·√(T−1) / √(1 − g3·SR + (g4−1)/4·SR²)], SR* from N trials [Bailey & López de Prado].")
    add("- **SPA:** Hansen's [2] consistent p-value of the honest net returns of {momentum, ridge, LightGBM, LSTM}")
    add("  against the honest 1/N portfolio, 2,000 bootstrap replications.")
    add("- **Verdict gate:** the fully honest cell must also pass DSR (≥ 0.95) and SPA (consistent p < 0.05).")
    add("")
    lt = leakage.get("checks", [])
    if lt:
        add("### Look-ahead tests")
        add("")
        add("| Check | Status | Detail |")
        add("|---|---|---|")
        for c in lt:
            add(f"| {c.get('name')} | {c.get('status')} | {c.get('detail', '')} |")
        add("")

    # 4. Results
    add("## 4. Results")
    add("")
    add("### 4.1 Alpha Survival Ladder (seed 42, net Sharpe)")
    add("")
    add("| Market | Model | Naive | + purge | + PIT universe | Honest (+ costs) | Loss | Shapley split | Shapley universe | Shapley costs |")
    add("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    markets = ladder.get("markets", {})
    for m in MARKETS:
        for model in MODELS:
            rec = markets.get(m, {}).get(model, {}).get("42")
            if not rec:
                continue
            path = rec.get("path", [])
            dec = rec.get("decomposition", {})
            sh = dec.get("shapley", {})
            p = {i: (path[i]["sharpe"] if i < len(path) else float("nan")) for i in range(4)}
            add(
                f"| {m} | {MODEL_LABEL[model]} | {f2(p[0])} | {f2(p[1])} | {f2(p[2])} | {f2(p[3])} | "
                f"{f2(dec.get('total_loss'))} | {f2(sh.get('split'))} | {f2(sh.get('universe'))} | {f2(sh.get('costs'))} |"
            )
    add("")
    add("Shapley values are loss contributions (positive = the safeguard lowers Sharpe; they sum to naive − honest).")
    add("")
    if figs.get("fig_ladder.png"):
        add("![Alpha Survival Ladder](figures/fig_ladder.png)")
        add("")

    add("### 4.2 Pre-registered hypotheses")
    add("")
    h1, h2, h3, h4 = hyp.get("H1", {}), hyp.get("H2", {}), hyp.get("H3", {}), hyp.get("H4", {})
    add("| ID | Hypothesis | Decision | Evidence |")
    add("|---|---|---|---|")
    h1_dec = "rejected in ≥1 market" if h1.get("rejected_any_market") else "not rejected"
    h1_ev = "; ".join(
        f"{m}: gap {f2(h1.get(m, {}).get('gap'))} [{f2(h1.get(m, {}).get('ci_low'))}, {f2(h1.get(m, {}).get('ci_high'))}] "
        f"({'rejected' if h1.get(m, {}).get('rejected') else 'not rejected'})"
        for m in MARKETS
    )
    add(f"| H1 | LightGBM's edge over ridge shrinks to insignificance after costs | {h1_dec} | {h1_ev} |")
    h2_dec = "rejected (LightGBM overstates)" if h2.get("rejected_any_market_lightgbm") else "not rejected"
    h2_ev = "; ".join(
        f"{m}: LightGBM inflation {f2(h2.get(m, {}).get('lightgbm', {}).get('mean_inflation'))} "
        f"[{f2(h2.get(m, {}).get('lightgbm', {}).get('ci_low'))}, {f2(h2.get(m, {}).get('lightgbm', {}).get('ci_high'))}]"
        for m in MARKETS
    )
    add(f"| H2 | Random K-fold overstates performance against purged walk-forward | {h2_dec} | {h2_ev} |")
    h3_dec = "rejected" if h3.get("rejected") else "not rejected"
    h3_ev = (
        f"post-drift GNN − tree F1 gap {f2(h3.get('post_drift', {}).get('gap_mean'), 3)} "
        f"[{f2(h3.get('post_drift', {}).get('ci_low'), 3)}, {f2(h3.get('post_drift', {}).get('ci_high'), 3)}], "
        f"{h3.get('post_drift', {}).get('n_seeds', '—')} seeds"
    )
    add(f"| H3 | Graph models do not beat tree models on BTC-X after the regime shift | {h3_dec} | {h3_ev} |")
    h4_dec = "rejected" if h4.get("rejected") else "not rejected"
    h4_ev = (
        f"DM statistic {f2(h4.get('dm_statistic'))}, one-sided p {fnum(h4.get('p_value'), 4)}, "
        f"OOS R² vs naive {fnum(h4.get('oos_r2_vs_naive'), 3)}"
    )
    add(f"| H4 | Price-driven entry forecasts difficulty better than a naive trend | {h4_dec} | {h4_ev} |")
    add("")
    gate = hyp.get("verdict_gate", {})
    for m in MARKETS:
        g = gate.get(m)
        if not g:
            continue
        add(
            f"- **Verdict gate ({m}):** {'PASS' if g.get('gate', {}).get('passed') else 'FAIL'} — best honest model "
            f"`{g.get('best_honest_model')}`, mean net Sharpe {f2(g.get('honest_net_sharpe_mean'))}, DSR "
            f"{fnum(g.get('dsr', {}).get('dsr'), 3)} ({'pass' if g.get('dsr_pass') else 'fail'}), SPA consistent p "
            f"{fnum(g.get('spa_p_consistent'), 3)} ({'pass' if g.get('spa_pass') else 'fail'}), N = {g.get('n_trials', '—')} trials."
        )
    add("")
    add("**Negative results.** " + (
        "No market passes the verdict gate: the honest Sharpe is not significant once the "
        f"{proto.get('trials_logged', '—')} logged configurations are counted (DSR ≈ 0, SPA p ≈ 1)."
        if not gate.get("overall", {}).get("passed") else "The verdict gate passes in at least one market; see per-market values above."
    ))
    add("")

    add("### 4.3 Frozen holdout (opened once)")
    add("")
    add("| Market | Model | Net Sharpe | Gross Sharpe | CAGR | Max DD | CVaR 95% | Cost drag | Window |")
    add("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for m in MARKETS:
        h = holdout.get("markets", {}).get(m, {})
        for model, mm in (h.get("models") or {}).items():
            add(
                f"| {m} | {model}{' (best)' if h.get('best_model') == model else ''} | {f2(mm.get('net_sharpe'))} | "
                f"{f2(mm.get('gross_sharpe'))} | {pct(mm.get('cagr'))} | {pct(-(mm.get('max_drawdown') or 0.0))} | "
                f"{pct(mm.get('cvar_95'))} | {pct(mm.get('total_cost'))} | {h.get('start', '—')} → {h.get('end', '—')} |"
            )
    add("")
    if figs.get("fig_holdout.png"):
        add("![Holdout equity](figures/fig_holdout.png)")
        add("")

    add("### 4.4 BTC-X Chain Graph")
    add("")
    lb = btcx.get("leaderboard", [])
    if lb:
        add("| Rank | Model | Family | Illicit F1 | PR-AUC | Recall @ top-k | F1 pre-drift | F1 post-drift |")
        add("|---:|---|---|---:|---:|---:|---:|---:|")
        for row in lb:
            add(
                f"| {row.get('rank')} | {row.get('model')} | {row.get('family')} | {fnum(row.get('f1_illicit'))} ± "
                f"{fnum(row.get('f1_illicit_std'))} | {fnum(row.get('pr_auc_illicit'))} ± {fnum(row.get('pr_auc_illicit_std'))} | "
                f"{fnum(row.get('recall_at_top_k'))} | {fnum(row.get('f1_pre_drift'))} | {fnum(row.get('f1_post_drift'))} ± "
                f"{fnum(row.get('f1_post_drift_std'))} |"
            )
        add("")
    if figs.get("fig_btcx.png"):
        add("![BTC-X per-step F1](figures/fig_btcx.png)")
        add("")

    add("### 4.5 MineAI readings A–D")
    add("")
    ab = readings.get("readings_ab", {})
    if ab:
        add(f"- **A–B (base case):** {ab.get('reading_text', '')}")
        be = ab.get("breakeven", {})
        add(
            f"  Break-even tariffs: S19j Pro ${fnum(be.get('s19j_pro'), 4)}, S21 Pro ${fnum(be.get('s21_pro'), 4)}, "
            f"S21 XP ${fnum(be.get('s21_xp'), 4)} per kWh. Loss probability (24 months, 2,000 paths): "
            + ", ".join(
                f"{k} {pct(v.get('loss_probability'))}" for k, v in (ab.get("simulation_base") or {}).items()
            )
            + "."
        )
    rc = readings.get("reading_c", {})
    if rc:
        add(
            f"- **C:** best of {rc.get('n_strategies')} zero-skill strategies over {rc.get('T_days')} days: analytical "
            f"expected max Sharpe {fnum(rc.get('analytical_expected_max_sharpe'))}, Monte Carlo mean {fnum(rc.get('mc_mean_max_sharpe'))}."
        )
    rd = readings.get("reading_d", {})
    if rd:
        add(f"- **D:** {rd.get('reading_text', '')}")
    add("")
    if figs.get("fig_mine.png"):
        add("![Miner margin vs tariff](figures/fig_mine.png)")
        add("")

    # 4.6 Regime dependence
    add("### 4.6 Regime dependence (yearly and volatility breakdown)")
    add("")
    if regimes.get("markets"):
        add(f"Honest Backtest Lab cell (purged walk-forward, {regimes['cell']['cost_bps']} bps + impact, point-in-time")
        add(f"universe), mean over seeds 42–44. Basis: {regimes['basis']}. A bar is *high-volatility* when the")
        add("benchmark's trailing volatility (window ending the bar before) is above the median of its own past values,")
        add("so the split uses no future data (`tests/test_regime.py` checks this on generated inputs).")
        add("")
        for m in MARKETS:
            mr = regimes["markets"].get(m)
            if not mr:
                continue
            add(f"**{m.capitalize()}** ({mr.get('eval_start')} to {mr.get('eval_end')}):")
            add("")
            add("| Model | Net Sharpe | High-vol | Low-vol | High − low | Years with Sharpe > 0 | Worst year |")
            add("|---|---|---|---|---|---|---|")
            for k in MODELS:
                r = mr["models"].get(k)
                if not r:
                    continue
                yrs = [y for y in r["years"] if y["sharpe_mean"] is not None]
                worst = min(yrs, key=lambda y: y["sharpe_mean"]) if yrs else None
                pos = sum(1 for y in yrs if y["sharpe_mean"] > 0)
                sign = "" if r["sharpe_gap_same_sign_all_seeds"] else " (sign varies by seed)"
                add(
                    f"| {MODEL_LABEL[k]} | {f2(r['overall_sharpe_mean'])} | {f2(r['volatility']['high']['sharpe_mean'])} | "
                    f"{f2(r['volatility']['low']['sharpe_mean'])} | {f2(r['sharpe_gap_high_minus_low_mean'])}{sign} | "
                    f"{pos} of {len(yrs)} | {worst['year'] if worst else '—'} ({f2(worst['sharpe_mean']) if worst else '—'}) |"
                )
            add("")
        add("Partial first and last years are included and marked in `artifacts/regimes.json`. Regime Sharpes")
        add("are point estimates over short sub-samples, without intervals; read them as a robustness check, not a result.")
        add("")
        if figs.get("fig_regimes.png"):
            add("![Net Sharpe by year](figures/fig_regimes.png)")
            add("")
    else:
        add("_Not run: `python scripts/run_regimes.py` writes `artifacts/regimes.json`._")
        add("")

    # 4.7 Vendor checks
    add("### 4.7 Vendor checks (schema, splits and bad ticks, cross-source)")
    add("")
    if audit.get("panels"):
        add("| Dataset | Rows | Tickers | Schema | Membership | Large moves (split-like / bad tick / other) |")
        add("|---|---|---|---|---|---|")
        for pnl in audit["panels"]:
            sc = pnl["schema"]
            mem = pnl.get("membership")
            jk = (pnl.get("jumps") or {}).get("by_kind", {})
            add(
                f"| `{pnl['dataset']}` | {sc['rows']:,} | {sc['tickers']} | {'pass' if sc['passed'] else 'FAIL: ' + '; '.join(sc['issues'])} | "
                f"{'—' if not mem else ('pass' if mem['passed'] else 'FAIL: ' + '; '.join(mem['issues']))} | "
                f"{jk.get('split_like', 0)} / {jk.get('bad_tick', 0)} / {jk.get('jump', 0)} |"
            )
        add("")
        add("Large moves are bar-to-bar price changes above 40%; the scan flags them for a human and never edits data.")
        if any(p.get("synthetic") for p in audit["panels"]):
            add("In the synthetic panels the generator crashes delisted names on their last day, so those moves are by design.")
        add("")
        if audit.get("cross_source"):
            for cs in audit["cross_source"]:
                rate = cs.get("mismatch_rate")
                add(
                    f"- Cross-source `{cs['source_a']}` vs `{cs['source_b']}`: {'pass' if cs['passed'] else 'FAIL'}, "
                    f"{cs['tickers_compared']} tickers, {cs['compared_returns']:,} returns, mismatch rate "
                    f"{'—' if rate is None else pct(rate, 2)} (tolerance {pct(cs['tolerance'], 1)})."
                )
        else:
            add(f"- Cross-source audit: {audit.get('cross_source_note')}")
        add("")
    else:
        add("_Not run: `python scripts/audit_data.py` writes `artifacts/data_audit.json`._")
        add("")

    # 5. Limits
    add("## 5. Limits")
    add("")
    add("| Threat | Why it bites | Control |")
    add("|---|---|---|")
    for t, w, c in THREATS:
        add(f"| {t} | {w} | {c} |")
    add("")
    add("What the data cannot show: these are synthetic panels; the Kaggle equity sets are prototype grade;")
    add("Elliptic labels are partial and its features anonymised; no claim is made about individuals. The")
    add("factorial audit shows how much Sharpe each safeguard removes — it does not prove that no edge exists.")
    add("")

    # 6. Reproducibility
    add("## 6. Reproducibility checklist")
    add("")
    add("1. Question + prior work: pre-registered H1–H4 committed before runs (`reports/preregistration.md`).")
    add("2. Data: manifest with SHA-256 (`data/manifest.yaml`); `scripts/build_demo_data.py` / `scripts/download_data.py`.")
    add("3. Method: fixed seeds; locked dependencies (`requirements.lock` for Python, `apps/web/package-lock.json` for the web app).")
    add("4. Results: one command rebuilds every figure: `python scripts/build_report.py`.")
    add("5. Limits: threats table above; tagged release matching this report.")
    add("")
    add("Commands: `build_demo_data.py` → `audit_data.py` → `run_campaign.py` → `run_btcx.py` → `run_mine.py` → `export_web_data.py` → `run_regimes.py` → `build_report.py`.")
    add("")

    add("## References")
    add("")
    for i, r in enumerate(REFERENCES, start=1):
        add(f"{i}. {r}")
    add("")
    add("Method sources outside the 20 (rank not claimed): Bailey & López de Prado (2014, J. Portfolio Mgmt, deflated")
    add("Sharpe); López de Prado (2016, same journal, HRP; 2018 book, purged CV); Weber et al. (2019, KDD workshop, Elliptic).")
    add("")
    add("_Before citing: open each paper and confirm ranks for its year on SCImago and the CORE portal._")
    add("")

    out = REPORTS / "paper.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[report] wrote {out} ({len(L)} lines), figures: {sum(bool(v) for v in figs.values())}/{len(figs)}", flush=True)


if __name__ == "__main__":
    main()
