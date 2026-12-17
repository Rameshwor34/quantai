# Pre-registration — QuantAI (F7)

**Date committed:** 16 December 2026
**Author:** Rameshwor Poudel
**Status:** fixed before any backtest is run. Do not edit after the first campaign run.

## Research question

How much of a machine-learning trading edge survives point-in-time data, purged validation, trading
costs and multiple-testing correction, and does the answer differ between equities and crypto?
The product is the instrument that answers it. A negative result is a valid, publishable-quality
outcome.

## Fixed hypotheses

| ID | Hypothesis | Test | Rejected if |
|---|---|---|---|
| H1 | LightGBM's edge over ridge shrinks to insignificance after costs | Paired block bootstrap, SPA [1,2] | net Sharpe gap CI excludes 0 |
| H2 | Random K-fold overstates performance against purged walk-forward | Same data and model, two splitters | no inflation across seeds |
| H3 | Graph models do not beat tree models on BTC-X after the regime shift | Train t 1–34, test t 35–49 | GNN illicit-F1 higher, CI above 0 |
| H4 | Price-driven entry forecasts difficulty better than a naive trend [18] | Rolling out-of-sample forecast, Diebold–Mariano | no significant error reduction |

Notes on decision rules (fixed now):

- **H1:** 95% paired block-bootstrap CI for net Sharpe(LightGBM) − net Sharpe(ridge). Report per market.
  SPA test of LightGBM against the model set (including ridge) with every trial counted.
- **H2:** mean over seeds of Sharpe(random K-fold) − Sharpe(purged walk-forward) with the same model,
  features and evaluation window. Inflation = positive difference. If the mean difference is ≤ 0 or
  its CI includes 0, H2 is not supported (not rejected) for that model/market.
- **H3:** per-seed illicit-class F1 on test steps 35–49. GNN family (GCN, GraphSAGE, EvolveGCN) vs
  tree family (random forest, LightGBM). H3 is rejected if the mean GNN − tree F1 gap has a 95%
  bootstrap CI above 0. Five seeds minimum.
- **H4:** Diebold–Mariano test on rolling out-of-sample squared-error loss differential between the
  price-driven difficulty forecast and a naive trend (driftless random walk). Reject H4 if the
  price-driven forecast has a significantly lower loss (one-sided p < 0.05).

## Fixed protocol

- Splitters: purged walk-forward (headline only), embargo = 1% of T; random K-fold (optimistic cell).
  Last 18 months frozen as a holdout, opened once.
- Costs: `cost_t = Σ|Δw_i|·(fee + half-spread_i + κ·σ_i·sqrt(|Δw_i|·Capital/ADV_i))`.
- Models: buy-and-hold, 1/N [9], 12–1 momentum, ridge, LightGBM [7], LSTM [6].
- BTC-X models: logistic, random forest, LightGBM, GCN [17], GraphSAGE, EvolveGCN [16]; train steps
  1–34, test steps 35–49; drift marker at t = 43; ≥ 5 seeds.
- Trial log: every configuration tried is appended (hash-chained, append-only). DSR and SPA count all.
- Verdict gate: the fully honest ladder cell must also pass DSR and SPA.
- Data: Kaggle register as in the guide; prototype-grade equity data acknowledged. Raw data never
  uploaded; Elliptic rows never published. `data/manifest.yaml` records source, licence, coverage,
  timestamps and SHA-256 for every file.
