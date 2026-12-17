# How much of a machine-learning trading edge survives point-in-time data, purged validation,
trading costs and multiple-testing correction? An Alpha Survival Ladder audit

**Date:** 2026-12-17 · **Author:** Rameshwor Poudel · **Repo:** Rameshwor34/quantai · **Roadmap:** F7

> QuantAI · F7 · Research and education only. Not financial advice. No live trading or mining.
>
> **Data note:** every number in this report comes from **SYNTHETIC demo data** built to follow the
> guide's schema and public counts (not real market data, and no Elliptic rows). Numbers are regenerated
> by `scripts/build_report.py` from `artifacts/`. Legal: Nepal Rastra Bank prohibits cryptocurrency
> trading and mining; BTC-X and MineAI are analysis and simulation only.

## 1. Question and prior work

How much of a machine-learning trading edge survives point-in-time data, purged validation, trading
costs and multiple-testing correction, and does the answer differ between equities and crypto? A negative
result is a valid, publishable-quality outcome. The contribution is a full 2×2×2 factorial audit (split ×
universe × costs) with Shapley attribution of the Sharpe loss, positioned against the multiple-testing and
leakage literature [3–6] and the ML asset-pricing protocol of [5].

## 2. Data

Synthetic panels with the guide's timeline: equities 240 names (survivors / delisted / late), 2,700 days,
252 periods per year; crypto 50 pairs, 2,700 days, 365 periods per year; a synthetic Elliptic-like graph
(203,769 nodes / 234,355 edges / 49 steps / 23 features, drift at t = 43); 120 synthetic BTC months.
The last 18 months of each panel are frozen as a holdout and opened once. The real Kaggle register
(ellipticco/elliptic-data-set CC BY-NC-ND 4.0, point-in-time S&P 500 membership, delisted names, etc.) is
implemented in `scripts/download_data.py`; raw data never leaves the desktop.

| Dataset (local manifest) | Rows | Bytes | Synthetic | SHA-256 (first 16) |
|---|---:|---:|:---:|---|
| `synthetic_equities_v1` | 602,133 | 9.1 MB | yes | `aa30d3273ba3599a…` |
| `synthetic_equities_membership_v1` | 240 | 0.0 MB | yes | `0c502642014003d7…` |
| `synthetic_crypto_v1` | 115,081 | 1.8 MB | yes | `ed25775ff945b62c…` |
| `synthetic_crypto_membership_v1` | 50 | 0.0 MB | yes | `88fdca21581fa03e…` |
| `synthetic_elliptic_v1` | 203,769 | 17.8 MB | yes | `818bdafdd4a85322…` |
| `synthetic_elliptic_edges_v1` | 234,355 | 1.3 MB | yes | `d8ce3f665f9e6624…` |
| `synthetic_btc_monthly_v1` | 120 | 0.0 MB | yes | `4827e418d7fa610d…` |
| `synthetic_example_graph_v1` | 320 | 0.1 MB | yes | `cd5970c7ca059945…` |

## 3. Method

- **Splitters:** purged walk-forward (headline only), 4 folds, embargo = 1% of T, purge of overlapping
  label windows; random K-fold (optimistic cell); 18-month frozen holdout.
- **Costs:** `cost_t = Σ|Δw_i|·(fee + half-spread_i + κ·σ_i·√(|Δw_i|·Capital/ADV_i))`; zero-cost cell vs
  honest cell (5 bps linear + κ = 0.1 impact at US$1bn capital).
- **Models:** buy-and-hold, 1/N [9], 12–1 momentum, ridge, LightGBM [7], LSTM [6].
- **Search budget:** every configuration is appended to the hash-chained trial log; DSR and SPA count all.
  Trials logged: **432**; seeds [42, 43, 44]; label horizon 5 days; honest cost 5 bps.
- **DSR:** DSR = Φ[(SR − SR*)·√(T−1) / √(1 − g3·SR + (g4−1)/4·SR²)], SR* from N trials [Bailey & López de Prado].
- **SPA:** Hansen's [2] consistent p-value of the honest net returns of {momentum, ridge, LightGBM, LSTM}
  against the honest 1/N portfolio, 2,000 bootstrap replications.
- **Verdict gate:** the fully honest cell must also pass DSR (≥ 0.95) and SPA (consistent p < 0.05).

### Look-ahead tests

| Check | Status | Detail |
|---|---|---|
| Truncation | pass | 3/3 tests passed |
| Canary | pass | 3/3 tests passed |
| Shuffled labels | pass | 3/3 tests passed |
| One-bar delay | pass | 4/4 tests passed |
| Cost monotonicity | pass | 3/3 tests passed |
| Universe | pass | 5/5 tests passed |

## 4. Results

### 4.1 Alpha Survival Ladder (seed 42, net Sharpe)

| Market | Model | Naive | + purge | + PIT universe | Honest (+ costs) | Loss | Shapley split | Shapley universe | Shapley costs |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| equities | Buy & hold | +1.14 | +1.14 | +1.04 | +1.04 | +0.10 | +0.00 | +0.10 | +0.00 |
| equities | 1/N | +1.11 | +1.11 | +0.98 | +0.97 | +0.13 | +0.00 | +0.13 | +0.00 |
| equities | 12–1 momentum | +1.47 | +1.47 | +2.04 | +1.58 | -0.11 | +0.00 | -0.57 | +0.46 |
| equities | Ridge | +1.40 | +0.89 | +2.16 | +1.33 | +0.07 | +0.36 | -1.28 | +0.99 |
| equities | LightGBM | +2.44 | +0.76 | +0.82 | -0.68 | +3.12 | +1.85 | -0.42 | +1.69 |
| equities | LSTM | -0.29 | +0.47 | +0.71 | -1.73 | +1.44 | -0.84 | -0.33 | +2.61 |
| crypto | Buy & hold | +0.17 | +0.17 | +0.10 | +0.10 | +0.06 | +0.00 | +0.06 | +0.00 |
| crypto | 1/N | +0.21 | +0.21 | +0.18 | +0.17 | +0.04 | +0.00 | +0.03 | +0.01 |
| crypto | 12–1 momentum | -0.41 | -0.41 | -0.48 | -0.90 | +0.49 | +0.00 | +0.07 | +0.42 |
| crypto | Ridge | +0.47 | -0.06 | +0.12 | -1.65 | +2.13 | +0.67 | -0.10 | +1.55 |
| crypto | LightGBM | +2.62 | +0.26 | +0.42 | -1.13 | +3.74 | +2.27 | -0.11 | +1.58 |
| crypto | LSTM | -0.31 | +1.03 | +0.74 | -0.90 | +0.59 | -1.04 | -0.08 | +1.71 |

Shapley values are loss contributions (positive = the safeguard lowers Sharpe; they sum to naive − honest).

![Alpha Survival Ladder](figures/fig_ladder.png)

### 4.2 Pre-registered hypotheses

| ID | Hypothesis | Decision | Evidence |
|---|---|---|---|
| H1 | LightGBM's edge over ridge shrinks to insignificance after costs | rejected in ≥1 market | equities: gap -2.01 [-2.89, -1.16] (rejected); crypto: gap +0.53 [-0.83, +1.85] (not rejected) |
| H2 | Random K-fold overstates performance against purged walk-forward | rejected (LightGBM overstates) | equities: LightGBM inflation +1.98 [+1.57, +2.38]; crypto: LightGBM inflation +2.73 [+1.59, +3.87] |
| H3 | Graph models do not beat tree models on BTC-X after the regime shift | rejected | post-drift GNN − tree F1 gap +0.029 [+0.023, +0.035], 5 seeds |
| H4 | Price-driven entry forecasts difficulty better than a naive trend | not rejected | DM statistic -1.75, one-sided p 0.9601, OOS R² vs naive -0.073 |

- **Verdict gate (equities):** FAIL — best honest model `momentum`, mean net Sharpe +1.58, DSR 0.000 (fail), SPA consistent p 1.000 (fail), N = 432 trials.
- **Verdict gate (crypto):** FAIL — best honest model `one_over_n`, mean net Sharpe +0.17, DSR 0.000 (fail), SPA consistent p 1.000 (fail), N = 432 trials.

**Negative results.** No market passes the verdict gate: the honest Sharpe is not significant once the 432 logged configurations are counted (DSR ≈ 0, SPA p ≈ 1).

### 4.3 Frozen holdout (opened once)

| Market | Model | Net Sharpe | Gross Sharpe | CAGR | Max DD | CVaR 95% | Cost drag | Window |
|---|---|---:|---:|---:|---:|---:|---:|---|
| equities | buy_and_hold | -0.22 | -0.22 | -38.7% | -85.6% | 9.4% | 0.3% | 2025-07-02 → 2026-12-31 |
| equities | one_over_n (best) | -0.18 | -0.18 | -36.0% | -83.9% | 9.2% | 0.8% | 2025-07-02 → 2026-12-31 |
| equities | momentum | -1.01 | -0.63 | -18.9% | -30.2% | 2.2% | 10.8% | 2025-07-02 → 2026-12-31 |
| equities | ridge | -2.10 | -0.68 | -35.1% | -51.7% | 2.2% | 42.4% | 2025-07-02 → 2026-12-31 |
| equities | lightgbm | -1.09 | +0.44 | -20.3% | -38.4% | 2.0% | 43.6% | 2025-07-02 → 2026-12-31 |
| equities | lstm | -1.34 | +0.33 | -23.6% | -36.2% | 2.1% | 46.6% | 2025-07-02 → 2026-12-31 |
| crypto | buy_and_hold | -0.22 | -0.22 | -38.7% | -85.6% | 9.4% | 0.3% | 2025-07-02 → 2026-12-31 |
| crypto | one_over_n (best) | -0.18 | -0.18 | -36.0% | -83.9% | 9.2% | 0.8% | 2025-07-02 → 2026-12-31 |
| crypto | momentum | -1.01 | -0.63 | -18.9% | -30.2% | 2.2% | 10.8% | 2025-07-02 → 2026-12-31 |
| crypto | ridge | -2.10 | -0.68 | -35.1% | -51.7% | 2.2% | 42.4% | 2025-07-02 → 2026-12-31 |
| crypto | lightgbm | -1.09 | +0.44 | -20.3% | -38.4% | 2.0% | 43.6% | 2025-07-02 → 2026-12-31 |
| crypto | lstm | -1.34 | +0.33 | -23.6% | -36.2% | 2.1% | 46.6% | 2025-07-02 → 2026-12-31 |

![Holdout equity](figures/fig_holdout.png)

### 4.4 BTC-X Chain Graph

| Rank | Model | Family | Illicit F1 | PR-AUC | Recall @ top-k | F1 pre-drift | F1 post-drift |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | graphsage | gnn | 0.486 ± 0.003 | 0.461 ± 0.001 | 0.443 | 0.798 | 0.000 ± 0.000 |
| 2 | gcn | gnn | 0.472 ± 0.002 | 0.438 ± 0.002 | 0.435 | 0.772 | 0.003 ± 0.002 |
| 3 | lightgbm | tree | 0.453 ± 0.004 | 0.419 ± 0.001 | 0.425 | 0.762 | 0.000 ± 0.000 |
| 4 | random_forest | tree | 0.448 ± 0.002 | 0.410 ± 0.002 | 0.419 | 0.765 | 0.000 ± 0.000 |
| 5 | logistic | linear | 0.419 ± 0.000 | 0.428 ± 0.000 | 0.429 | 0.703 | 0.000 ± 0.000 |
| 6 | evolvegcn | gnn | 0.264 ± 0.029 | 0.208 ± 0.069 | 0.269 | 0.403 | 0.083 ± 0.014 |

![BTC-X per-step F1](figures/fig_btcx.png)

### 4.5 MineAI readings A–D

- **A–B (base case):** At $47.4k and 134.68 T, revenue is about $0.022 per TH/s per day. Break-even tariffs: $0.031 (S19j Pro), $0.062 (S21 Pro), $0.068 (S21 XP) per kWh, before hardware, cooling and labour.
  Break-even tariffs: S19j Pro $0.0313, S21 Pro $0.0615, S21 XP $0.0683 per kWh. Loss probability (24 months, 2,000 paths): s19j_pro 99.6%, s21_pro 76.4%, s21_xp 65.8%.
- **C:** best of 100 zero-skill strategies over 1161 days: analytical expected max Sharpe 1.179, Monte Carlo mean 1.174.
- **D:** Shuffled K-fold reports strong skill in pure noise (mean AUC 0.651); chronological splits do not (0.528). Purging added no visible gain (0.531 vs 0.528).

![Miner margin vs tariff](figures/fig_mine.png)

## 5. Limits

| Threat | Why it bites | Control |
|---|---|---|
| Survivorship | Failed firms and delisted coins vanish | Point-in-time membership; coverage %; negative control (survivors-only cell). |
| Look-ahead | Revised or same-bar data enters features | Truncation test; one-bar delay; z-scores/label winsorisation fit on training rows only. |
| Selection bias | Many runs, best one reported | Append-only hash-chained trial log; DSR and SPA count every configuration tried. |
| Regime dependence | One bull market explains the result | Yearly breakdown; high and low volatility periods. |
| Label uncertainty | Elliptic labels are partial, features anonymised | Report unknown share; no claims about individuals. |
| Vendor error | Splits, gaps, bad ticks | Schema checks; cross-source sample audit. |

What the data cannot show: these are synthetic panels; the Kaggle equity sets are prototype grade;
Elliptic labels are partial and its features anonymised; no claim is made about individuals. The
factorial audit shows how much Sharpe each safeguard removes — it does not prove that no edge exists.

## 6. Reproducibility checklist

1. Question + prior work: pre-registered H1–H4 committed before runs (`reports/preregistration.md`).
2. Data: manifest with SHA-256 (`data/manifest.yaml`); `scripts/build_demo_data.py` / `scripts/download_data.py`.
3. Method: fixed seeds; locked dependencies (`pyproject.toml`, `apps/web/package-lock.json`).
4. Results: one command rebuilds every figure: `python scripts/build_report.py`.
5. Limits: threats table above; tagged release matching this report.

Commands: `build_demo_data.py` → `run_campaign.py` → `run_btcx.py` → `run_mine.py` → `export_web_data.py` → `build_report.py`.

## References

1. White (2000). A reality check for data snooping. Econometrica 68(5). — data-snooping test
2. Hansen (2005). A test for superior predictive ability. J. Bus. Econ. Stat. 23(4). — SPA gate
3. Harvey, Liu, Zhu (2016). …and the cross-section of expected returns. Rev. Fin. Stud. 29(1). — multiple testing
4. Kapoor, Narayanan (2023). Leakage and the reproducibility crisis in ML-based science. Patterns 4(9). — leak taxonomy
5. Gu, Kelly, Xiu (2020). Empirical asset pricing via machine learning. Rev. Fin. Stud. 33(5). — ML protocol
6. Fischer, Krauss (2018). Deep learning with LSTM for financial market predictions. Eur. J. Oper. Res. 270(2). — LSTM baseline
7. Ke et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. NeurIPS. — main model
8. Grinsztajn, Oyallon, Varoquaux (2022). Why do tree-based models still outperform deep learning on tabular data? NeurIPS. — model choice
9. DeMiguel, Garlappi, Uppal (2009). Optimal versus naive diversification. Rev. Fin. Stud. 22(5). — 1/N baseline
10. Ledoit, Wolf (2017). Nonlinear shrinkage of the covariance matrix for portfolio selection. Rev. Fin. Stud. 30(12). — covariance
11. Rockafellar, Uryasev (2002). Conditional value-at-risk for general loss distributions. J. Bank. Fin. 26(7). — CVaR
12. Novy-Marx, Velikov (2016). A taxonomy of anomalies and their trading costs. Rev. Fin. Stud. 29(1). — cost model
13. Liu, Tsyvinski, Wu (2022). Common risk factors in cryptocurrency. J. Finance 77(2). — crypto factors
14. Makarov, Schoar (2020). Trading and arbitrage in cryptocurrency markets. J. Fin. Econ. 135(2). — venue frictions
15. Elmougy, Liu (2023). Demystifying fraudulent transactions and illicit nodes in the Bitcoin network. ACM KDD. — Elliptic++
16. Pareja et al. (2020). EvolveGCN: evolving graph convolutional networks for dynamic graphs. AAAI. — temporal GNN
17. Kipf, Welling (2017). Semi-supervised classification with graph convolutional networks. ICLR. — GCN
18. Prat, Walter (2021). An equilibrium model of the market for Bitcoin mining. J. Polit. Econ. 129(8). — mining entry
19. Cong, He, Li (2021). Decentralized mining in centralized pools. Rev. Fin. Stud. 34(3). — pool risk
20. Stoll, Klaaßen, Gallersdörfer (2019). The carbon footprint of Bitcoin. Joule 3(7). — energy panel

Method sources outside the 20 (rank not claimed): Bailey & López de Prado (2014, J. Portfolio Mgmt, deflated
Sharpe); López de Prado (2016, same journal, HRP; 2018 book, purged CV); Weber et al. (2019, KDD workshop, Elliptic).

_Before citing: open each paper and confirm ranks for its year on SCImago and the CORE portal._

