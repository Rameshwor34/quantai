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
- [x] Clean-copy rebuild and fixes (21 Dec 2026, Linux cloud build, locked deps): every synthetic
      artifact, `reports/paper.md` and `apps/web/public/data` regenerated from the committed code.
      Fixed two reporting bugs (erratum in paper §4.2): the equities holdout was computed on the
      crypto panel, and H2/H4 labels were inverted against the pre-registered table.
- [x] Real data without Kaggle (21 Dec 2026): Coin Metrics point-in-time crypto panel (79 assets
      ever in a monthly top-40, 9 that stopped trading), real H1/H2/ladder/holdout on crypto, real
      H4 on BTC difficulty 2012–2026, S&P 500 survivorship measured from fja05680. Paper §4.8,
      Method page "Real data results", `DATASETS.md`.
- [x] Real equities and real Elliptic (24 Dec 2026): S&P 500 panel from two vendors (720 of 773 members since 2016,
      86–98% of member-days a year), H1/H2/ladder/holdout, Elliptic H3 with 5 seeds, factor attribution, overfitting
      probability, break-even cost, "Real evidence" page. Fixed a universe leak in the real crypto cells (paper §4.8.2).
- [x] Website on GitHub Pages (24 Dec 2026): guide at `/quantai/` and the static web app at `/quantai/app/`, published
      with `scripts/publish_site.py`.
- [x] Statistical input integrity (25 Dec 2026): exact observation pairing, finite inputs, CSCV tie-break, calendar checks for H4, read-only replay CLI and regression tests. See `reports/statistical_input_integrity.md`.
- [ ] AWS deploy: waits for the owner's AWS account and spend OK (US$5 budget).

## Extension milestones (M01–M40)

See the [40-milestone register](reports/extension_40_milestones.md) for each deliverable, acceptance evidence, practitioner/research value and outstanding experimental reruns.

## Second extension (M41–M80)

The [second 40-milestone register](reports/extension_80_milestones.md) adds research diagnostics, evidence comparison, versioned replay receipts, API workflows and a label-safe development sample.

## Current results

See the two result tables in `README.md` and `reports/paper.md`; both are built from the stored artifacts.
