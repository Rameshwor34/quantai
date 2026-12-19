# QuantAI build plan (roadmap F7, ~150 h)

Built from `QuantAI_F7_Build_Guide.pdf` (Rameshwor Poudel, 16 December 2026).

## Milestones

| Stage | Hours | Deliverable | Done when |
|---|---|---|---|
| M0 Foundation | 10 | Repo, CI, data manifest, size check, pre-registration | clean clone passes CI |
| M1 Engine | 25 | Walk-forward engine, baselines, costs | matches hand-computed toy portfolio |
| M2 ML + leakage | 25 | LightGBM, LSTM, purged CV, DSR, SPA, bootstrap, DM | all look-ahead tests pass |
| M3 Portfolio/risk | 25 | HRP, mean-variance, 1/N, CVaR, stress | constraints and bounds tested |
| M4 BTC-X + MineAI | 25 | Graph leaderboard (5 seeds), miner simulator, readings A–D | seeded results reproduce |
| M5 Web product | 30 | Four screens, API, mobile layout, loading/error states | a stranger finishes a run unaided |
| M6 Ship + report | 10 | AWS deploy, teardown test, paper-style report | report includes negative results |

## Work order

1. **M0** — `CLAUDE.md`, plan, `git init`, `.gitignore`, pre-commit + gitleaks, pyproject, CI workflow,
   data register + manifest admission gate, download script, size check, pre-registration H1–H4.
2. **M1** — cost model, metrics, backtest engine (one-bar delay), baselines (buy-and-hold, 1/N,
   12–1 momentum), toy-portfolio hand check.
3. **M2** — purged walk-forward + random K-fold + nested tuning + 18-month holdout, ridge, LightGBM,
   LSTM, DSR, SPA / reality check, paired block bootstrap, Diebold–Mariano, hash-chained trial log,
   the six leakage tests.
4. **M3** — HRP, mean-variance (Ledoit–Wolf shrinkage), 1/N, CVaR LP (`cvxpy`), efficient frontier,
   rolling VaR/CVaR, turnover, stress windows, weight heat-map.
5. **M4** — BTC-X graph pipeline (train t 1–34, test t 35–49, 5 seeds, drift marker t = 43): logistic,
   random forest, LightGBM, GCN, GraphSAGE, EvolveGCN. MineAI simulator + readings A–D.
6. **M5** — FastAPI (Mangum) + Next.js static site: Backtest Lab, Risk Studio, BTC-X Chain Graph,
   MineAI Desk, Method & data. Dark terminal theme, mobile layout, loading/error states.
7. **M6** — report builder (paper skeleton, negative results, reproducibility checklist), SAM template,
   teardown, `ship.ps1`, deployment docs. **AWS deploy + public release wait for the user's OK.**

## Status

- [x] M0 Foundation
- [x] M1 Engine
- [x] M2 ML + leakage (6/6 look-ahead checks pass)
- [x] M3 Portfolio/risk
- [x] M4 BTC-X + MineAI (leaderboard 5 seeds, H3 rejected; readings A–D; H4 not rejected)
- [x] M5 Web product (static export built; API tests pass; previewed on 127.0.0.1:8080)
- [ ] M6 Ship + report — report + figures built; `infra/template.yaml`, `ship.ps1`, `teardown.ps1`
      written; repo made **public** on 17 Dec 2026 after gitleaks found no leaks in the full
      history. Real-data path verified end to end on 17 Dec 2026 (288 runs, 432 trials,
      trial log verified) using public data (Yahoo Finance, S&P 500 membership). **AWS
      deploy is the only open item:** no AWS credentials are configured on this desktop,
      and the deploy needs the owner's spend OK (US$5 budget)
- [x] M6 threats-to-validity controls (19 Dec 2026): regime breakdown (`scripts/run_regimes.py`,
      paper §4.6), vendor checks (`scripts/audit_data.py`, paper §4.7), Hypothesis property tests,
      infra guardrail tests, `requirements.lock`. Clean-clone demo build fixed (it failed on the
      local-only real-data manifest entries).
- [ ] Clean-copy rebuild (19 Dec 2026, Linux, locked deps): the equities/crypto campaign, H1, H2, the
      ladder and the verdict gate reproduce to float precision; BTC-X GNN numbers shift slightly
      (EvolveGCN most; H3 still rejected, gap +0.022 [+0.009, +0.036]). **H4 does not reproduce:**
      the committed code gives *rejected* (DM +4.58, OOS R² 0.69) where the published result says
      *not rejected* (DM −1.75). On synthetic data H4 is fixed by the generator, which builds
      difficulty from 0.35 × last month's price return. The published `reports/paper.md` and
      `apps/web/public/data` have not been regenerated yet; that waits for the owner's decision.

## Current results (synthetic demo data)

- Campaign: 432 trials (hash-chained, verified), 288 Lab runs; gate FAIL in both markets
  (DSR ≈ 0, SPA consistent p = 1.0).
- H1: rejected in equities (LightGBM − ridge net Sharpe gap −2.01 [−2.89, −1.16]); not rejected
  in crypto (+0.53 [−0.83, +1.85]).
- H2: rejected in both markets for LightGBM (inflation +1.98 equities, +2.73 crypto).
- H3: rejected (post-drift GNN − tree illicit F1 gap +0.029 [0.023, 0.035], 5 seeds).
- H4: not rejected (Diebold–Mariano −1.75, one-sided p 0.96).
- Holdout opened once; see `artifacts/holdout.json` and `reports/paper.md`.
