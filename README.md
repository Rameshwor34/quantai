# QuantAI — an evidence-first quant research platform

**Website:** [<ins>Read the project guide</ins>](https://rameshwor34.github.io/quantai/) · [<ins>Open the interactive web app</ins>](https://rameshwor34.github.io/quantai/app/)

**Roadmap project F7 · Rameshwor Poudel**

> QuantAI · F7 · Research and education only. Not financial advice. No live trading or mining.

QuantAI measures how much of a machine-learning trading edge survives point-in-time data, purged
validation, trading costs and multiple-testing correction, and whether the answer differs between
equities and crypto. The product is the instrument that answers it. A negative result is a valid outcome.

The **Real evidence** page shows the studies on real public data (aggregates only). The interactive pages run on
**synthetic demo data** that follows the guide's schema and public counts. No raw data is uploaded and no Elliptic rows are published.

## Screens

| Screen | What a reviewer can do | API |
|---|---|---|
| **Backtest Lab** (`/`) | Pick universe, model, splitter, costs and seed; see equity curve, drawdown and the **Alpha Survival Ladder** (2×2×2 factorial, Shapley attribution, verdict gate) | `POST /runs`, `GET /runs/{id}` |
| **Validate strategy** (/validate) | Import paired daily returns locally, compare descriptive metrics, cost sensitivity and export aggregate receipt without upload | - |
| **Trading Desk** (/trading-desk) | [Guided fictional walkthrough](reports/trading_demo_walkthrough.md): USD and fractional review, depth and receipts; optional [private free-data and paper console](reports/connected_paper_frontier.md), no real execution | - |
| **Paper Lab** (/paper) | Inspect the pinned offline synthetic paper order lifecycle, cash, reservations and halt outcomes | - |
| **Forecast validation** (/forecast) | Private cutoff-aware paired AI forecast scoring, calibration and issue-cluster uncertainty | - |
| **Private portfolio** (/portfolio) | Locally import declared long-only holdings, exact multicurrency valuation and concentration | - |
| **Evidence Desk** (/evidence-desk) | Validate selected aggregate receipts locally, compare evidence categories, and export redacted status | - |
| **Project Launcher** (/project-launcher) | Run up to three private strategy, forecast and portfolio validations locally; export redacted completion status | - |
| **Portfolio Stress Lab** (/portfolio-stress) | Apply hypothetical instrument, currency and FX shocks locally with exact attribution and redacted export | - |
| **Stress Evidence Review** (/stress-review) | Independently review paired aggregate stress and valuation receipts in-browser | - |
| **Executed fill ledger** (/ledger) | Reconcile customer-owned executions and declared closing balances locally | - |
| **Guided Rehearsal** (/demo-tour) | Execute bounded synthetic workflow checks with clear limitations and redacted completion status | - |
| **Market Terminal** (/market-terminal) | Replay synthetic or authorized local trade/index observations by receipt cutoff, filter venue-specific watchlist, inspect historical price and withhold stale or sequence-invalid readouts; no live feed. [Private append-only capture CLI and browser import](reports/product_market_capture_store.md) | - |
| **Market data intake** (/market-intake) | Validate private OHLCV coverage and information-time assumptions locally | - |
| **Declared Session Ledger** (/session-ledger) | Validate caller-declared UTC sessions and gap/availability support | - |
| **Source Coverage Explorer** (/source-coverage) | Review pinned local current CFTC aggregate and recapture boundaries | - |
| **Model Evidence Review** (/model-evidence) | Review pinned retrospective same-support open-interest diagnostics and explicit limitations | - |
| **Portfolio Tables** (/portfolio-tables) | Local private CSV/JSON intake, exact valuation when complete, redacted export | - |
| **Buyer Pilot Scorecard** (/buyer-scorecard) | Local pinned technical and time-gate review; no actual buyer acceptance | - |
| **Asia-Pacific Reference Review** (/asia-pacific) | Pinned ECB/BIS date-label coverage and mechanical checks; RBA acquisition blocked | - |
| **Snapshot Bridge** (/snapshot-bridge) | Pinned private fixed-basket valuation attribution; no realized performance | - |
| **Source Preflight Review** (/source-preflight) | Local pinned redacted diagnostics; no auto-dispatch or actual validation | - |
| **Treasury Coverage Review** (/treasury-coverage) | Pinned private current quote-label coverage and retrospective lag/age support | - |
| **Validation Change Control** (/change-control) | Local pinned two-revision review; retest, rights and actual approval separate | - |
| **Macro Feature Review** (/macro-feature-review) | Pinned exploratory incremental error and same-support baseline; no model promotion | - |
| **Paper Risk Review** (/paper-risk) | Inspect pinned prospective shadow-risk aggregate evidence and withheld valuations | - |
| **Buyer Readiness Review** (/buyer-readiness) | Check native local readiness commitments and missing commercial prerequisites without clearance or valuation | - |
| **Real evidence** (`/evidence`) | See what survives on real S&P 500, crypto, Bitcoin difficulty and Elliptic data: verdicts, survival ladder, factor alphas, data coverage | — |
| **Risk Studio** (`/risk`) | HRP vs mean–variance vs 1/N vs min-CVaR: weights, efficient frontier, rolling VaR/CVaR, stress windows, weight heat-map | `POST /portfolio/optimise` |
| **BTC-X Chain Graph** (`/btcx`) | Leaderboard (illicit F1, PR-AUC, recall@top-k), per-step curve with the drift marker at t = 43, H3 test, interactive synthetic example graph | `GET /btcx/metrics` |
| **MineAI Desk** (`/mine`) | Sliders for BTC price, difficulty, tariff and rig; margin/day, break-even tariff, loss probability, halving scenario, readings A–D | `POST /mine/simulate` |
| **Method & data** (`/method`) | Research question, H1–H4 verdicts, maths, leakage tests, dataset register, holdout, threats, references, legal line | — |

## Financial validity audit (new offline lane)

The [320-item audit progress index](reports/financial_validity_audit_progress.json) preserves the original priority classes and distinguishes tested implementation scope from evidence gates and outstanding items. It does not mark partial implementations as audit closure.

The [Phase A financial validity milestone](reports/financial_validity_milestone_a1.md), [risk-conventions follow-up](reports/financial_validity_milestone_a2.md), and [source-clock and rights admission](reports/financial_validity_milestone_a3.md) document strict dated return, benchmark and impact admission with matched risk-free metrics and a local synthetic arithmetic example. This is a separate offline research path, not a real-market campaign rerun or evidence of commercial readiness. The [dated NAV reconciliation](reports/financial_validity_milestone_b1.md) separates external-flow-adjusted TWR and money-weighted returns. The [cash-funded execution integration](reports/financial_validity_milestone_b2.md) uses dynamic NAV and separately reconciles modeled costs and a zero-friction counterfactual. The [unhedged FX return bridge](reports/financial_validity_milestone_b3.md) distinguishes local and common-currency returns, enforces matching FX boundary support, and withholds hedge-adjusted performance. The [conditional free-cash accrual](reports/financial_validity_milestone_b4.md) separates stipulated day-count interest from market P&L, modeled costs and the matched risk-free benchmark. The [all-candidate discrepancy review](reports/financial_validity_milestone_b5.md) compares every flagged historical price jump on matching native predecessor labels, withholds unsupported comparisons and preserves the original panel. The [daily membership coverage audit](reports/financial_validity_milestone_b6.md) distinguishes priced-member counts from complete same-date benchmark or replication-proxy weight support. The [strict liquidity basis](reports/financial_validity_milestone_b7.md) separates contemporaneous raw-close/share-volume proxies from adjusted returns and withholds volume-dependent features when support is unavailable. The [fixed opening-value missing-return bounds](reports/financial_validity_milestone_b8.md) complement equal-count bounds without inventing delisting recoveries or relaxing missing-held-return rejection. The [fixed-income model lane](reports/financial_validity_milestone_b9.md) derives dated discounted cashflows, clean/dirty price, coupon carry and roll, reinvestment and key-rate/parallel risk from explicit modeled par curves, not yield changes presented as realized bond returns. The [generated corporate-action conversion review](reports/financial_validity_milestone_b10.md) separates pending cash/share consideration and untradeable unknown exits from explicit final settlement, preserving v1 receipts. The [generated distribution classification review](reports/financial_validity_milestone_b11.md) adds explicit ex/record/payable clocks, special-income and return-of-capital classification and stated basis reconciliation without inferring tax treatment. The [generated subscription-rights review](reports/financial_validity_milestone_b12.md) accounts separately for fractional/whole rights, explicit subscription cash debits, received shares and sale/lapse claims without assuming expiry recovery. The [listing seasoning gate](reports/financial_validity_milestone_b13.md) distinguishes declared listing evidence from index membership and requires explicit supported warmup before strict tabular decisions. The [benchmark mandate optimizer](reports/financial_validity_milestone_b14.md) enforces dated complete benchmark and classification claims, absolute and active group limits, and model tracking-error constraints for hypothetical causal targets. The [gap-aware drawdown chart correction](reports/financial_validity_milestone_b15.md) withholds unsupported NAV and drawdown, preserves exact calendar gaps and historical snapshot bytes, and checks the same path in the export, API and browser. The [explicit investor risk-budget review](reports/financial_validity_milestone_b16.md) exposes signed marginal and component risk, stated shares and their deviations across feasible causal alternatives, with a reproducible private JSON/Markdown workflow and pinned synthetic comparison. The [prior covariance and window sensitivity review](reports/financial_validity_milestone_b17.md) compares 60/120/252-period allocations on common decision dates, prior chronological halves, tail reweighting and explicit PSD correlation/volatility stresses without selecting a winning horizon. The [expected-return estimation review](reports/financial_validity_milestone_b18.md) compares a declared mean prior, shrinkage and robust uncertainty penalty with separate fixed-target forecast error and costed hypothetical replay on matched synthetic later blocks. The [cost-aware integer-lot rebalance](reports/financial_validity_milestone_b19.md) optimizes hypothetical actual opening holdings with minimum trade/cap/turnover constraints, exact fee/spread/cash/odd-lot ledger, explicit settlement and target residual, with a reproducible local CLI. The [dated issuer concentration and mark coverage review](reports/financial_issuer_concentration_coverage.md) reuses the native security master and exact private multicurrency valuation, aggregates linked issuers, discloses stale and unpriced support, and withholds incomplete NAV weights. The [signed leverage and stipulated financing review](reports/financial_signed_leverage_financing.md) separates gross and signed net risk against exact equity NAV, distinct funding pockets, conditional collateral gaps and opening-balance accrual, withholding unsupported exposure and never executing a transfer or trade. The [configurable fictional tax-lot scenario overlay](reports/financial_tax_lot_scenarios.md) reuses the exact native integer-lot ledger, compares explicitly stipulated stated-basis lot selections and bounded complete fixed-quantity search, checks the separate model cash debit and resulting target/financing feasibility without applying real tax rules. The [dated mandate replay](reports/financial_dated_mandate_replay.md) pins the as-known and active versions, retains native predecessor decisions, checks cash-only stipulated withdrawals and stops at an unresolved new mandate without relaxing it. The [frozen synthetic cross-market transfer](reports/financial_cross_market_transfer.md) aligns native interval returns, fits source-only models before evaluation, compares separately calibrated target baselines and preserves negative transfer results on matched fictional support. The [fictional token migration and entitlement review](reports/financial_token_entitlement_review.md) distinguishes chain-contract units from display tickers, independently observed conversion and distribution claims, and conditional reference valuation without assuming actual realizability. The [separately governed fictional signed target grid](reports/financial_signed_target_grid.md) checks exact prior-only risk, gross/net and funding constraints, restricted proceeds, and independent fixed-target stress without changing the long-only engine or recommending actual exposure. The [fictional impact-channel sensitivity](reports/financial_impact_channel_sensitivity.md) conditionally fits distinct temporary and persistent price-response forms on generated prior observations and reconciles the same stipulated cash/mark path, without claiming real impact calibration. The [generated REIT income and rate-sensitivity review](reports/financial_reit_rate_sensitivity.md) distinguishes equity/mortgage exposure, exact paid-income returns, a separate matched reference and prior-block rate association versus explicitly stipulated debt repricing; real REIT evidence remains external. The [fictional lending and collateral impairment review](reports/financial_fictional_lending_economics.md) separates strictly prior stipulated supply/debt accrual, paid fictional fees, pledged collateral and unresolved threshold breaches without real protocol or historical rate claims. The [fixed prior GARCH conditional volatility review](reports/financial_garch_conditional_review.md) retains every stationary grid candidate and compares frozen one-observation GARCH against native historical and EWMA on the two known generated panels, including mixed and negative outcomes. The [isolated counterparty recovery and cash-timing review](reports/financial_counterparty_recovery_review.md) distinguishes gross and stipulated within-pool derivative netting, trapped nominal recoveries, and pre-/post-receipt funding gaps under fictional default without implying legal rights. The [private historical Treasury scenario review](reports/financial_historical_curve_scenario_review.md) verifies four fixed historical source windows and coherent two-factor mappings to stipulated exposures without publishing raw quotes or claiming realized crisis replication. The [private historical joint Treasury/dollar factor review](reports/financial_historical_joint_factor_review.md) uses pinned same-date reference shocks, fixed fictional exposures, explicit missing support and prior separately stratified covariance/correlation without actual hedge or distribution claims. The [private local filing-text admission review](reports/financial_filing_text_admission.md) binds caller-declared issuer/accession/source and conservative availability, fixed lexical counting and a generated-only negative/mixed incremental forecast diagnostic without acquiring any actual filing. The [pretrained candidate boundary](reports/financial_pretrained_candidate_boundary.md) reviews one pinned lightweight model candidate and tests local byte preflight and generated mock-only quantile scoring, withholding all actual pretrained performance claims. The [prospective precision planner](reports/financial_validity_milestone_c1.md) translates explicitly stipulated economic margins and dependence assumptions into a sample-size sensitivity grid without opening any new holdout. The [private analyst report workflow](reports/financial_validity_milestone_d1.md) renders the same validated local financial results as readable Markdown or full JSON, with a fictional end-to-end example and report-digest cross-check. The [local contract and operator boundaries](reports/financial_audit_local_contract.md) document compatibility, failure recovery and privacy requirements for this new workflow.

### Finance-first audit coverage

All 320 original audit IDs now have a source-linked disposition in the [machine-readable audit register](reports/financial_validity_audit_progress.json). Coverage is not closure: scoped implementations are distinct from partial evidence, engineering gaps, external gates, inherent limits and preserved negative results.

- [ETF/index constituent lifecycle and missing weight](reports/financial_benchmark_constituent_replay_guide.md), [independent statement reconciliation](reports/financial_validity_account_statement_bridge.md), and [tax-lot accounting sensitivity](reports/financial_remaining_risk_review.md).
- [Actual archived BLS headline release revision comparison](reports/financial_bls_archived_release_revision.md), [generated issue-clock feature panel and fixed drift support](reports/financial_issue_clock_feature_panel_guide.md), and [fit versus prior-only allocation metrics](reports/financial_fit_vs_prior_allocation.md).
- [Hypothetical mining lifecycle and financing economics](reports/financial_validity_mine_lifecycle_economics.md), kept separate from the investment research product.
- [Remaining market/data evidence](reports/financial_data_evidence_review_q001_q120.md), [research and commercial gaps](reports/financial_remaining_research_product_gaps.md), [execution/account crosswalk](reports/financial_validity_q221_q260_crosswalk.md), and [observed Linux CPU dependency profile](reports/financial_ci_cpu_profile.md).

No rights clearance, third-party operational acceptance, actual investable return, or deployment is inferred from these results.

### Finance-first implementation continuation (local research)

The following additions are separate offline valuation/economic research lanes. Real market data rights, actual account and execution evidence, and independent prospective evaluation remain unresolved. The audit register distinguishes partial evidence from scope-limited verification; it is not a release or financial-performance certificate.

- [Dated equity security-master and lot/ADR review](reports/financial_equity_security_master_guide.md) and [filing-accession annual asset turnover](reports/financial_sec_annual_asset_turnover_guide.md).
- [Derivatives, FX forwards, credit and funding economics](reports/financial_validity_derivative_economics.md), [finite-grid option-chain calibration](reports/financial_validity_option_chain_calibration.md), and [fictional perpetual funding/depeg/collateral economics](reports/financial_validity_crypto_perpetual_economics.md).
- [Multi-horizon risk and censored drawdown](reports/financial_horizon_risk_audit.md), [factor and reverse stress](reports/financial_factor_stress_audit.md), and [matched-intent displayed-depth cost audit](reports/financial_validity_execution_depth.md).
- [Prospective research and consented reviewer protocol](reports/financial_study_reviewer_protocol.md), [data-source decision matrix](reports/financial_pilot_source_decision_matrix.md), and [costed free-first funding pilot](reports/financial_funding_pilot_plan.md).

All current example outputs are mathematical/generated or clearly scoped existing research observations; no live orders, externally connected accounts, paid data, customer acceptance or Q1/A* publication are claimed.

Further financial-model additions (local scope):

- [Private noncommercial dollar-reference downside](reports/private_dollar_reference_stress_guide.md) and [venue custody, transfer and shortfall](reports/financial_validity_crypto_venue_liquidity.md). No restricted source or derived value is public.
- [Cross-market fund/ADR and cash benchmark](reports/financial_validity_cross_market_fund_economics.md), [inflation-linked cashflows](reports/financial_validity_inflation_linked_economics.md), and [liability and cashflow gap](reports/financial_liability_gap_audit.md).
- [Fixed capital-size grid](reports/financial_capital_grid_audit.md), [bounded discrete lot/cost frontier](reports/financial_discrete_portfolio_audit.md), and [forecast-to-economic utility](reports/financial_forecast_economic_guide.md).
- [Fixed analyst-budget screening economics](reports/aggregate_screening_review_economics_guide.md) and [private package-level finance operator](reports/financial_review_operator.md).

## Research evidence revision

Read [the scientific evidence revision companion](reports/research_evidence_revision.md) and [the source-pinned documentary claim ledger](reports/research_claim_registry.json) before interpreting the historical headline tables. They distinguish corrected real graph evidence, reopened synthetic results, local provenance sensitivities and controlled mathematical/engineering witnesses.

## Headline results on real data

> **Historical evidence snapshot (December 24, 2026):** the table and graph/mining results below predate the December 25 engineering corrections. Full real-equity and crypto model campaigns have not been rerun. The real graph replay has now completed; corrected aggregate conclusions are separately documented in [the M280 completion report](reports/extension_280_milestones.md#m280-completed-independently-reconciled-registered-real-replay). The corrected synthetic equities and crypto replays are documented separately below. Risk Studio's 24 synthetic snapshots were rebuilt from the committed return panels; see [the 40-milestone register](reports/extension_40_milestones.md) for verification, precise limits and rerun instructions.

S&P 500 equities (720 point-in-time members, evaluated 2020-09-25 to 2025-06-23) and the monthly top-40 crypto assets. Net Sharpe ratios.

| | S&P 500 equities | Crypto top 40 |
|---|---|---|
| LightGBM, naive backtest (seed 42) | +1.20 | +2.19 |
| LightGBM, honest backtest (seed 42) | **−0.56** | **−0.93** |
| LightGBM, honest backtest (mean of 3 seeds) | −0.55 | −0.45 |
| H1: LightGBM's edge over ridge vanishes after costs | not rejected, gap −0.32 [−0.74, +0.09] | not rejected, gap −0.55 [−1.69, +0.65] |
| H2: random K-fold overstates LightGBM | supported, +0.90 [+0.58, +1.21] | not supported, +1.05 [−1.27, +3.37] |
| Verdict gate (DSR and SPA) | FAIL: best honest model is buy-and-hold (+0.92) | FAIL: best honest model is buy-and-hold (+0.92) |

- **H3 (Elliptic graph, historical snapshot):** graph models trail trees by 0.31 F1 pooled; the old post-drift gap +0.006 supported rejection. **Corrected full registered replay:** pooled gap -0.2990 (95% seed interval [-0.3181,-0.2799]); post-drift gap +0.00008 ([-0.00694,+0.00710]); H3 is not rejected in either window. See the independent M280 completion report above and [the minimal public aggregate witness](reports/registered_graph_replay_summary.json). This is not a prospective or operational AML result.
- **H4 (Bitcoin difficulty)** is not supported: DM +0.35, one-sided p 0.36, 166 monthly forecasts.
- **Limits:** 53 of 773 index members have no usable free price history, so some survivorship bias remains. The crypto holdout was evaluated a second time after a universe leak was fixed; the correction is in `reports/paper.md` §4.8.2.

## Results on the synthetic demo data

| ID | Hypothesis | Decision | Evidence |
|---|---|---|---|
| H1 | LightGBM's edge over ridge shrinks to insignificance after costs | rejected in equities; not rejected in crypto | equities gap −2.04 [−2.97, −1.16]; crypto gap +0.16 [−1.23, +1.51] |
| H2 | Random K-fold overstates performance against purged walk-forward | supported in equities; supported in crypto (LightGBM) | inflation +2.09 [+1.52, +2.66] equities, +3.08 [+2.38, +3.78] crypto |
| H3 | Graph models do not beat tree models on BTC-X after the regime shift | rejected | post-drift GNN − tree illicit F1 gap +0.029 [+0.023, +0.035], 5 seeds |
| H4 | Price-driven entry forecasts difficulty better than a naive trend | supported (built into the generator) | Diebold–Mariano +4.58, one-sided p 0.000 |
| Gate | Fully honest cell must pass DSR and SPA | **FAIL** in both markets | SPA consistent p 1.00 equities, 1.00 crypto |

Failure to exclude zero in the H1 Sharpe-gap confidence interval does **not** establish equivalence or prove that the edge vanishes. It means the available paired sample does not distinguish the gap from zero at that confidence level. The legacy bootstrap `p_value` is a resampling tail fraction, not a null-centered test p-value.

_Negative results are reported, not hidden._ See `reports/paper.md` (built by `scripts/build_report.py`).

## Architecture

Heavy work stays on the desktop; AWS only serves.

```
Desktop\quantai\
├─ apps\api          FastAPI + Pydantic + Mangum (serves precomputed runs, small optimisations)
├─ apps\web          Next.js 15.5.29 static export + TypeScript + Tailwind + ECharts + Sigma.js
├─ src\quantai\
│  ├─ data           loaders, point-in-time universe, manifest (SHA-256 admission gate), synthetic generators
│  ├─ backtest       engine, cost model, baselines + ML models, alpha survival ladder
│  ├─ validate       purged splitters, DSR, SPA/reality check, bootstrap, DM test, trial log
│  ├─ portfolio      HRP, mean-variance (Ledoit–Wolf), 1/N, CVaR LP, VaR/CVaR, stress
│  ├─ btcx           BTC-X graph data, node/graph models, per-step protocol
│  └─ mine           miner margin, break-even tariff, Monte Carlo simulator
├─ tests\            unit tests + tests\leakage (6 mandatory look-ahead checks)
├─ scripts\          build_demo_data, audit_data, verify_data, download_data, run_campaign, run_btcx, run_mine, export_web_data, run_regimes, build_report, size_check
├─ infra\            template.yaml (SAM), samconfig.toml, teardown.ps1
├─ reports\          preregistration.md, paper.md, figures/
├─ ship.ps1          tests → commit/push → web build → image → ECR → sam deploy → sync → invalidate
└─ .github\workflows\ci.yml   ruff, tests, leakage suite, web build, OIDC deploy
```

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python scripts\build_demo_data.py   # synthetic panels + manifest
.\.venv\Scripts\python scripts\audit_data.py       # schema checks, split / bad-tick scan (vendor-error control)
.\.venv\Scripts\python scripts\verify_data.py      # compare each real dataset with an independent source
.\.venv\Scripts\python scripts\run_campaign.py      # 432 trials, 288 Lab runs, ladder, H1/H2, holdout (~11 min)
.\.venv\Scripts\python scripts\run_btcx.py          # BTC-X leaderboard + H3 (~7 min)
.\.venv\Scripts\python scripts\run_mine.py          # MineAI readings A–D + H4 (~1 min)
.\.venv\Scripts\python scripts\export_web_data.py   # public web JSON + leakage status
.\.venv\Scripts\python scripts\run_regimes.py      # yearly + high/low volatility breakdown (regime control)
.\.venv\Scripts\python scripts\build_report.py      # reports\paper.md + figures
```

Web (static export):

```powershell
npm --prefix apps/web install
npm --prefix apps/web run build          # -> apps\web\out
npm --prefix apps/web run dev            # http://127.0.0.1:3000
```

Publish the website (guide and web app) to GitHub Pages from a pushed commit:

```powershell
.\.venv\Scripts\python scripts\publish_site.py          # build and check only
.\.venv\Scripts\python scripts\publish_site.py --push   # publish and confirm the live pages
```

To host it under another sub-path, set `NEXT_PUBLIC_BASE_PATH` (for example `quantai/app`) before the build.

Serve the static export locally: `python -m http.server 8080 --directory apps/web/out`.

API (optional, live mode):

```powershell
.\.venv\Scripts\python -m uvicorn quantai_api.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
# then build the web app with NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000
```

## Threats-to-validity controls

The guide's threats table is answered with code, not prose:

| Threat | Control | Where |
|---|---|---|
| Regime dependence | Yearly breakdown and high/low volatility regimes of the honest cell; a bar's regime uses only earlier bars | `quantai.validate.regime`, `scripts/run_regimes.py`, paper §4.6 |
| Vendor error | Schema and membership checks on every local panel; split / bad-tick / jump scan; cross-source sample audit (`--compare A B`) | `quantai.data.audit`, `scripts/audit_data.py`, paper §4.7 |
| Data authenticity | Each real dataset compared with an independent source; thresholds fixed in the script; failures published | `quantai.data.authenticity`, `scripts/verify_data.py`, paper §4.9 |

Real data also gets an identity check: where two vendors overlap, their returns must agree before a symbol is trusted
(`quantai.data.equities`), and `scripts/run_diagnostics.py` reports overfitting probability, factor alpha and break-even cost.

The cross-source audit needs two vendors for the same tickers and dates, so it does not run on the synthetic
demo (one source per market). With real data: `python scripts/audit_data.py --compare vendor_a.parquet vendor_b.parquet`.

## Research extension and experiment replay

The [second 40-milestone register](reports/extension_80_milestones.md) documents M41–M80, read-only data/market audits, rolling tail-risk diagnostics, version-aware A/B comparisons and replay commands. For a local frozen-commit job use `python scripts/replay_quantai.py plan --help`, then explicitly run into a fresh artifact folder and verify its receipt. Existing historical campaign results remain unchanged. The [third milestone register](reports/extension_120_milestones.md) records M81-M120, their verification and the completed, receipted full synthetic equities replay (reopened synthetic holdout, not new real-market evidence). Risk Studio now provides interactive prior-only historical VaR/ES and drawdown diagnostics; the independent campaign audit is available through `python scripts/audit_campaign_artifacts.py <artifact-directory>`. The [fourth milestone register](reports/extension_160_milestones.md) records causal crypto provenance, hypothetical liquidity-constrained execution, tail-risk benchmarks, temporal AML policy audits, mining cash-flow scenarios and a date-matched campaign comparison. The [fifth milestone register](reports/extension_200_milestones.md) links the integrated execution, risk, crypto admission and AML aggregate workflows, bounded APIs, execution workbench, and repeatable documentation-only evidence bundle. The [sixth milestone register](reports/extension_240_milestones.md) covers cutoff-only peg-proxy sensitivity, resumable model studies, multiplicity-aware tail-risk inference, bounded AML failure analysis, API safeguards, pinned Git release preflight, and the completed corrected synthetic crypto campaign (reopened synthetic holdout, not new real-market evidence). The [seventh milestone register](reports/extension_280_milestones.md) records the offline equity rebuild, controlled ground-truth experiments, causal allocator/execution integration, bounded API observability, release usability and full local package witness. The [eighth milestone register](reports/extension_320_milestones.md) documents source-adjustment provenance limitations, matched post-hoc campaign inference, robust-allocation stress, feature timing sensitivity, offline API client/portable recipes, and exact-lock dependency reconciliation. The [ninth milestone register](reports/extension_360_milestones.md) documents provider attestation, checkpointed development/full graph recovery, hypothetical mining stress, local CLI recipes, and byte-identical package builds. The [tenth milestone register](reports/extension_400_milestones.md) covers attested panel admission, verified development artifacts, complete-month H4 robustness, full structural graph diagnostics, portable aggregate evidence and the packaged read-only `quantai` command. The [eleventh milestone register](reports/extension_440_milestones.md) explains decision-clock vintage replay, prospective-style fixture locks, H4 interval diagnostics, partial graph calibration checks, contract compatibility, current readiness and observed-runtime snapshot. The [twelfth milestone register](reports/extension_480_milestones.md) links separated causal data, allowlisted experiment plans, primal-dual stress certificates, complete-only graph family audit, typed API contracts, research command plans and aggregate test receipts.
- [M481-M520: research reliability and evidence admission](reports/extension_520_milestones.md).
- [M521-M560: research controls and corrected graph visibility](reports/extension_560_milestones.md).
- [M561-M600: uncertainty, conformance and supply-chain evidence](reports/extension_600_milestones.md).
- [M601-M640: membership-source uncertainty, inference and release hardening](reports/extension_640_milestones.md).
- [M641-M680: scientific robustness and portable verification](reports/extension_680_milestones.md).
- [M681-M720: scientific validity and manuscript evidence](reports/extension_720_milestones.md).
- [M721-M760: robustness, artifact integrity and public reviewer packet](reports/extension_760_milestones.md).
- [M761-M800: conformal shift, covariance, data availability and verified API evidence](reports/extension_800_milestones.md).
- [M801-M840: joint calibration, nested inference, HTTP integrity and synthetic witness annex](reports/extension_840_milestones.md).
- [M841-M880: rank reliability, missing-tail bounds, clustered selection and reproducibility](reports/extension_880_milestones.md).
- [M881-M920: cohort observability, conditional skill, ES attribution and CLI integrity](reports/extension_920_milestones.md).
- [M921-M960: minute-bar support, rare tails, nested ES and resumable workflows](reports/extension_960_milestones.md).
- [M961-M1000: holdings observability, robust risk, semantic recipes and public-source package](reports/extension_1000_milestones.md).
- [M1001-M1040: delisted inputs, attribution, Wasserstein risk and verified extraction](reports/extension_1040_milestones.md).
- [M1041-M1080: global macro/FX inputs, private validation and offline paper replay](reports/extension_1080_milestones.md).
- [M1081-M1120: commodity, multicurrency, AI forecast and evidence-dossier validation](reports/extension_1120_milestones.md).
- [M1121-M1160: regional factors, quote normalization, forecast workbench and private portfolio intake](reports/extension_1160_milestones.md).
- [M1161-M1200: BIS rates, causal forward-paper scheduling, private portfolio UI and actual commodity research](reports/extension_1200_milestones.md).
- [M1201-M1240: private project workflows, checkpoint recovery and real macro/FX research](reports/extension_1240_milestones.md).
- [M1241-M1280: private equity-curve intake, multi-instrument paper replay, portfolio stress and printable reviews](reports/extension_1280_milestones.md).
- [M1281-M1320: executed-ledger reconciliation, operational stress grid, private stress lab and global macro risk](reports/extension_1320_milestones.md).
- [M1321-M1360: private ledger and stress review, transaction cost attribution, acceptance rehearsal and regional factors](reports/extension_1360_milestones.md).
- [M1361-M1400: market data intake, shadow risk, guided rehearsal, evaluation kit and Treasury curve research](reports/extension_1400_milestones.md).
- [M1401-M1440: browser market intake, shadow-risk review, lifecycle import, buyer-readiness and CFTC futures source](reports/extension_1440_milestones.md).
- [M1441-M1480: CFTC context and multi-year futures research, discrepancy triage and private buyer UX evaluation](reports/extension_1480_milestones.md).
- [M1481-M1520: grouped navigation, declared sessions, paper transport simulation, local capability measurement and current CFTC capture](reports/extension_1520_milestones.md).
- [M1521-M1560: session and source coverage UI, generated incident recovery, private evidence preview and new BLS macro data](reports/extension_1560_milestones.md).
- [M1561-M1600: quantitative coverage visuals, portfolio table adapter, simulated microstructure, source rights review and actual ridge benchmark](reports/extension_1600_milestones.md).
- [M1601-M1640: local model and portfolio table workflows, generated execution sensitivity, hypothetical pilot costs and blocked oil-source witness](reports/extension_1640_milestones.md).
- [M1641-M1680: independent buyer-pilot scorecard, Asia-Pacific source quality, exact multicurrency attribution and generated multi-venue status](reports/extension_1680_milestones.md).
- [M1681-M1720: private package acceptance, actual Treasury/CFTC context coverage, browser evidence reviews and generated cross-currency venue exposure](reports/extension_1720_milestones.md).
- [M1721-M1760: founder discovery, actual current Treasury data, onboarding, import diagnostics and operational acceptance](reports/extension_1760_milestones.md).
- [M1761-M1800: generated read-only provider status, actual global coverage, source preflight review, owner rights and evidence change control](reports/extension_1800_milestones.md).
- [M1801-M1840: actual Canada-US reference coverage, portable generated trial, current Treasury review, local handoff and generated activity receipts](reports/extension_1840_milestones.md).
- [M1841-M1880: fixed macro-feature negative experiment, local trial readiness, change review, Python SDK and generated statement windows](reports/extension_1880_milestones.md).
- [M1881-M1920: generated prospective registry, private trial evaluations, negative macro review, SDK jobs and statement revisions](reports/extension_1920_milestones.md).
- [M1921-M1960: declared dependency advisory review, macro calibration, trial browser review, runtime tolerances and paper evidence chain](reports/extension_1960_milestones.md).
- [M1961-M2000: web dependency remediation, unresolved Python candidate review, chart migration, historical interval calibration and local admission fence](reports/extension_2000_milestones.md).
- [M2001-M2040: official funding references, generated journal recovery, trial activation, SDK archives and OI interval review](reports/extension_2040_milestones.md).
- [M2041-M2080: official UK curve coverage, funding browser review, return interoperability and generated fee parity](reports/extension_2080_milestones.md).
- [M2081-M2120: shared return workflow parity, Singapore money stocks, private UK coverage, SDK status exchange and generated action entitlement](reports/extension_2120_milestones.md).
- [M2121-M2160: generated evaluator journey, Federal Reserve broad-dollar context, Singapore survey browser, SDK snapshot comparison and settlement boundary](reports/extension_2160_milestones.md).
- [M2161-M2200: H.10 browser review, generated product overview, Treasury TIC data, synthetic-only API and borrow evidence](reports/extension_2200_milestones.md).
- [M2201-M2240: generated evaluator challenges, actual prior TIC context, TIC browser, Python-to-Node wire and collateral haircut evidence](reports/extension_2240_milestones.md).
- [M2241-M2280: bounded OpenStatz comparison, actual TIC sign disagreement, local prior-context UI, schema compatibility and cash funding evidence](reports/extension_2280_milestones.md).
- [M2281-M2320: local native capacity, private BTC regional attribution, TIC disagreement review, resource admission and post-outflow valuation](reports/extension_2320_milestones.md).
- [M2321-M2360: private 49-industry weighting context, refreshed portable trial, BTC category-only review, guarded jobs and paired mark sensitivity](reports/extension_2360_milestones.md).
- [M2361-M2400: private industry covariance, trial diagnostics, generated acceptance and settlement revisions](reports/extension_2400_milestones.md).
- [M2401-M2440: SEC admission prototype, founder onboarding, bounded CI, replacement lineage and accessible navigation](reports/extension_2440_milestones.md).
- [M2441-M2480: commodity context, interactive validation lab, extracted source CI, session evidence and explicit intake](reports/extension_2480_milestones.md).
- [M2481-M2520: BTC controls, reviewer handoff, two-leg FX evidence, stress comparison and exact portability](reports/extension_2520_milestones.md).
- [M2521-M2560: CPI timing sensitivity, generated triage, venue-status evidence, forecast interpretation and release impact](reports/extension_2560_milestones.md).
- [M2561-M2600: CPI negative control, actual scope probes, futures variation, evidence desk and stdlib source portability](reports/extension_2600_milestones.md).
- [M2601-M2640: residual-scale controls, remediation review, options, buyer navigator and historical test handoff](reports/extension_2640_milestones.md).
- [M2641-M2680: tail missingness, minimal pilot, loan accrual, portfolio admission and docs-only ancestry](reports/extension_2680_milestones.md).
- [M2681-M2720: funding robustness, selected demo, dividend controls, market intake and evidence ledger](reports/extension_2720_milestones.md).
- [M2721-M2760: cross-session alignment, portable generated outputs, lot evidence, paper-risk export and CI policy drift](reports/extension_2760_milestones.md).
- [M2761-M2800: FX aggregation, browser-ready pilot, independent ledger bridge, guided rehearsal and wheel rights](reports/extension_2800_milestones.md).
- [M2801-M2840: factor rounding, interpretation exercise, FX chronology, print completeness and root license indicator](reports/extension_2840_milestones.md).
- [Private validation project guide](reports/private_validation_project_guide.md).
- [Evidence Desk guide](reports/private_evidence_desk_guide.md).
- [Forward checkpoint guide](reports/forward_checkpoint_guide.md).
- [Macro/FX source alignment](reports/macro_fx_alignment_pilot.md).
- [FX retrospective model study](reports/fx_reference_forecast_pilot.md).
- [Three-minute generated onboarding pilot](reports/generated_onboarding_pilot_guide.md).
- [BIS rate source pilot](reports/bis_policy_rate_pilot.md).
- [Offline forward-paper guide](reports/forward_paper_guide.md).
- [Commodity forecast research](reports/commodity_forecast_pilot.md).
- [Private portfolio browser guide](reports/private_portfolio_browser_guide.md).
- [Regional factor source pilot](reports/global_factor_source_pilot.md).
- [Offline quote stream guide](reports/quote_stream_guide.md).
- [Private forecast validation browser guide](reports/forecast_validation_browser_guide.md).
- [Four-family evidence dossier](reports/local_evidence_dossier_v2_guide.md).
- [Private portfolio intake](reports/private_portfolio_intake_guide.md).
- [World Bank commodity pilot](reports/worldbank_commodity_pilot.md).
- [Multicurrency valuation guide](reports/multicurrency_valuation_guide.md).
- [Local evidence dossier quickstart](reports/local_evidence_dossier_guide.md).
- [100-point global commercial roadmap](reports/commercial_roadmap.md).
- [Offline paper replay guide](reports/paper_replay_guide.md).
- [Treasury macro pilot guide](reports/treasury_macro_pilot.md).
- [Commercial source-rights routing policy](reports/commercial_source_policy.json) (not legal clearance).
- [Verified public source package extraction guide](reports/public_source_extraction.md).
- [Extended scientific evidence and replication companion](reports/research_extension_evidence_companion.md).
- [Pinned declared-lock CycloneDX dependency inventory](reports/dependency_inventory_cdx.json) (not a complete build SBOM or vulnerability/license clearance).


### Installed read-only evidence verification

After installing an appropriate local wheel or editable package, use the read-only `quantai` console command. Explicit source paths and independently pinned SHA-256 are mandatory for the graph, dependency inventory and test-receipt checks. These commands do not train, submit trades, contact external services or establish operational/scientific validity.

```powershell
quantai verify-graph-summary reports/registered_graph_replay_summary.json --expected-sha256 f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460
quantai verify-dependency-inventory reports/dependency_inventory_cdx.json --repo . --expected-sha256 e02996b00f8691a64b61b0a4594db6c6b37a1daf855e137ee3415419cf15dfc0
quantai audit-npm-lock --repo . --revision 8864f559d0917a9b36efa428c5119e7454697f35
quantai verify-test-receipt <local-aggregate-receipt.json> --expected-sha256 <independently-known-digest>
```

The dependency inventory replay requires the pinned source commit in local Git history. The aggregate test receipt verifier cannot reverify absent raw JUnit. No package distribution or commercial license clearance is implied.

### Public reviewer packet

Build the deterministic public reviewer ZIP from the pinned M720 revision (requires local Git history). It contains the scientific companion, curated claims and their exact historical source report bytes, the corrected graph aggregate, and declared dependency inventory/source manifests. It contains no raw market data, model weights, individual transaction predictions, secrets or raw test logs. The packet verifier runs offline without a Git checkout after downloading the verification tool.

```powershell
python scripts/build_reviewer_packet.py build --revision 5bc6aad0c30eabfcf41c934a78f47fdb72b794a7 --out reviewer-packet.zip
python scripts/build_reviewer_packet.py verify --file reviewer-packet.zip --expected-sha256 44e662fce8138f8a87d41b251e3091f73fd235e4bebd67a4f06b7cf9a0c17d58
```

This is a documentary and aggregate arithmetic packet, not an externally replicated empirical result, complete SBOM or legal/market clearance. The current CI also rebuilds the exact source-pinned archive into runner temporary storage.

## Public artifact release gate

Verify the exact committed synthetic/aggregate release with `python scripts/verify_public_artifacts.py --verify-receipt reports/public_artifact_receipt.json --summary`. After a reviewed regeneration of public outputs, rebuild the byte receipt using `python scripts/verify_public_artifacts.py --write-receipt`. This validates catalogue identity and the published bytes, not scientific truth. AWS deployment additionally requires the explicit `QUANTAI_DEPLOY_ENABLED=true` repository variable and an already authorized role; the variable is not enabled here.

## Tests

```powershell
.\.venv\Scripts\python -m pytest -q                 # all tests
.\.venv\Scripts\python -m pytest -q tests\leakage   # six look-ahead checks (CI fails if any fail)
.\.venv\Scripts\python -m ruff check src scripts apps/api tests
```

Leakage suite: **truncation** (features unchanged when later rows are deleted), **canary** (a planted future
column is caught), **shuffled labels** (skill ≈ 0), **one-bar delay** (a signal trades no earlier than the
next bar), **cost monotonicity** (higher fees never raise net return), **universe** (no ticker trades outside
its membership dates).

**Statistical input integrity:** paired methods require equal lengths, finite observations, and identical ordered indices when both inputs are labelled; CSCV never imputes missing returns as zero. Replay existing local trial panels and BTC monthly data with `python scripts/audit_statistical_inputs.py --artifacts-dir artifacts --data-dir data`. It prints aggregates only and never trains or writes data. See [validation record](reports/statistical_input_integrity.md).

Beyond the leakage suite: **property-based tests** (Hypothesis, `tests/test_properties.py`) check the core maths
on generated inputs (costs non-negative and monotone in fees, purged walk-forward never trains on a label that
reaches the test block, DSR never rises with more trials, HRP weights valid and scale-invariant, CVaR ≥ VaR,
miner margin monotone with an exact break-even), and **infra guardrail tests** (`tests/test_infra.py`) read
`infra/template.yaml` and fail CI if it adds a service outside the allowed list, drops the `project=quantai`
tag, opens a bucket, caches POST, raises the Lambda timeout or concurrency, or widens the OIDC role beyond
`Rameshwor34/quantai` on `main`.

Locked Python dependencies: `requirements.lock` (all platforms, Python 3.12; `make lock` re-resolves it).

## Data

- **Synthetic demo (default):** `scripts/build_demo_data.py` writes deterministic panels to `data/raw/synthetic/`
  and `data/processed/elliptic_synthetic/`, and records SHA-256 hashes in `data/manifest.yaml`. Public counts:
  equities 240 names × 2,700 days; crypto 50 pairs × 2,700 days; Elliptic-like graph 203,769 nodes / 234,355 edges
  / 49 steps / 23 features; 120 BTC months.
- **Real studies:** the full command list is in `DATASETS.md`.
- **Real sources (optional):** put `KAGGLE_USERNAME` and `KAGGLE_KEY` in `.env`, then run
  `scripts/download_data.py`. The dataset register (licences, coverage, catches) is on the Method & data page
  and in `data/manifest.yaml`.
- **Admission gate:** named source, usable licence, timestamps that allow point-in-time joins, measured coverage,
  SHA-256 in `data/manifest.yaml`.
- **Campaign data switch:** `scripts/run_campaign.py --data real` reads panels from `data/raw/real/` with the
  same schema as the synthetic panels (long `date,ticker,close,volume` parquet and membership intervals
  `ticker,start,end`). The default is `--data synthetic`.
- **Never:** upload raw data, commit `*.csv`/`*.parquet`/`artifacts/`/`.env`, or publish Elliptic rows
  (CC BY-NC-ND 4.0).

## API

Mounted at `/` and `/api`. Public demo serves **precomputed** runs only; it never trains a model in the
request path.

| Endpoint | Request → response |
|---|---|
| `GET /health` | `{status, runs, trials, data, disclaimer}` |
| `POST /runs` | `{universe, model, splitter, cost_bps, seed} → {run_id}` (404 if not precomputed) |
| `GET /runs/{id}` | metrics, DSR, equity series, ladder, data note, git commit |
| `POST /portfolio/optimise` | `{returns_set, method, alpha, bounds} → {weights, VaR, CVaR, frontier, comparison, …}` |
| `POST /mine/simulate` | `{price, difficulty, tariff, rig, …} → {margin, breakeven, loss_probability, quantiles, halving}` |
| `GET /btcx/metrics` | leaderboard, per-step curves, H3 test |
| `GET /hypotheses` | H1–H4 verdicts |
| `GET /readings` | MineAI readings A–D |

## Deploy (requires the owner's explicit OK)

**Nothing is deployed automatically.** Before any AWS resource is created, the owner must approve the
resource list and monthly cost. AWS footprint: two private S3 buckets (Block Public Access + CloudFront OAC),
CloudFront (static site + `/api/*` → Lambda Function URL, never caches POST), Lambda container (ECR, 5 reserved
concurrencies, 30 s timeout), IAM OIDC role restricted to `Rameshwor34/quantai` branch `main`, CloudWatch
alarms (7-day logs), Budgets alert (US$5), region `ap-south-1`, tag `project=quantai`. No EC2, NAT, RDS or
SageMaker.

```powershell
# 1) one-time: deploy the stack with your alert email (shows the change set first)
sam build -t infra/template.yaml
sam deploy --config-file infra/samconfig.toml --parameter-overrides "AlertEmail=you@example.com"
# 2) after approval: one command from the desktop
.\ship.ps1 -msg "milestone M6"
# 3) tear everything down (keeps all local files)
.\infra\teardown.ps1
```

The GitHub repo is **public** (released 17 December 2026). The secret scan passed before the release:
gitleaks ran over the full git history with no leaks, and the check runs in pre-commit and CI. No raw data,
no secrets and no Elliptic rows are tracked.

## Guardrails

1. Never upload raw data. Never publish Elliptic rows.
2. No exchange keys, orders, wallets, or mining code — BTC-X and MineAI are analysis and simulation only.
3. Ask before AWS spending or publishing; ask before every push, because this repository is public.
4. Folder + Docker use under 10 GB (`python scripts/size_check.py`).
5. Secrets stay out of commits and chat (`.env` is git-ignored; gitleaks in pre-commit and CI).
6. Only S3 (×2), CloudFront, Lambda, ECR, CloudWatch, Budgets, IAM OIDC. Tag `project=quantai`.
7. Honest reporting: label synthetic/simulated numbers; report negative results.

## Global research scope and jurisdictional boundaries

Nepal Rastra Bank prohibits cryptocurrency trading and mining. BTC-X and MineAI are analysis and simulation
only: no exchange account, wallet, order routing or rig. This site is not marketed as trading or investment
advice.

## Licence

Python package metadata declares MIT, but root license and notice files are absent; the current declaration is not a verified grant. Third-party datasets retain their own terms (see the dataset register and source-rights review). Commercial redistribution is not cleared. Research and education
only. Not financial advice. No live trading or mining.
