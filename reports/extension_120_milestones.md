# QuantAI third extension: M81–M120

**Date:** 25 December 2026. Starting revision: 0963a38. Continues [M41–M80](extension_80_milestones.md).
Engineering evidence, controlled historical reconstructions and synthetic experiments do not establish prospective investment returns, operational AML accuracy or mining profitability.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M81 | Membership snapshot coverage gate and explicit as-of attestation | Prevents silently extending historical universe coverage |
| M82 | Adjusted-price, timezone, missing-volume and cached-source validation | Avoids mixing incompatible price series |
| M83 | Per-row source, adjustment, timezone, membership and identity-seam provenance | Makes historical return assumptions inspectable |
| M84 | Matched-spell vendor-conflict sensitivity; excludes ambiguous identity seams | Separates vendor reconciliation from instrument substitution |
| M85 | Deterministic input/output fingerprints and manifest updates | Enables evidence reproduction |
| M86 | Pre-write canonical schema, membership, chronology and quality checks | Blocks inconsistent panel builds |
| M87 | Preselected block-length sensitivity envelopes | Shows dependence on serial-correlation assumptions |
| M88 | Prespecified practical-equivalence margins and descriptive interval containment | Distinguishes small effects from meaningful ones |
| M89 | Holm multiple-comparison correction | Controls family-wise false positives under its assumptions |
| M90 | Exact binomial Monte Carlo intervals and plus-one estimate | Quantifies finite-resampling uncertainty |
| M91 | Contiguous leave-block-out influence analysis | Reveals dependence on individual market periods |
| M92 | QR-stabilized, rank/conditioning and date-validated HAC attribution | Improves numerical and chronological defensibility |
| M93 | Predetermined causal walk-forward rebalance schedule | Prevents portfolio-selection look-ahead |
| M94 | Equal-weight, inverse-volatility, HRP and minimum-variance allocation | Enables controlled allocator comparison |
| M95 | Concentration diagnostics and training-only shrinkage Euler attribution | Explains risk concentration |
| M96 | Self-financing NAV including two-sided costs and drift | Prevents optimistic transaction-cost accounting |
| M97 | Fixed-target cost sensitivity | Isolates execution-friction assumptions |
| M98 | Out-of-sample-only portfolio summaries | Separates fitted and evaluated results |
| M99 | Deterministic label-blind bounded graph sampling | Enables affordable exploratory AML debugging |
| M100 | Atomic resumable aggregate checkpoints with graph/config/source identity | Preserves experiment integrity on interruption |
| M101 | Chronologically separate development-only detection threshold | Avoids test-label threshold optimization |
| M102 | Training-prior and always-negative imbalance baselines | Puts minority-class performance in context |
| M103 | Whole-step bootstrap, regime gap and leave-step-out diagnostics | Exposes time-period sensitivity |
| M104 | Separate exploratory CLI with resumable model runs | Keeps exploratory findings out of registered H3 verdict |
| M105 | Prior-window empirical VaR/ES API | Provides reproducible historical-risk research |
| M106 | Capped seeded circular-block calibration intervals | Makes uncertainty assumptions explicit |
| M107 | Drawdown peak, trough, recovery, duration and censoring API | Quantifies sustained portfolio stress |
| M108 | Mining uptime, auxiliary energy, fixed costs and undefined break-even | Makes operating assumptions auditable |
| M109 | Bounded common-seed mining sensitivity variants | Reduces scenario-comparison noise |
| M110 | Deterministic aggregate CSV export tied to panel digest | Enables independent analysis |
| M111 | Strict synthetic-panel validation and predetermined client allocation | Avoids optimized look-ahead |
| M112 | Prior-only rolling empirical VaR and fractional ES | Provides interactive historical forecast evaluation |
| M113 | Strict/weak coverage, tie counts and hit clustering | Reveals breaches and persistence |
| M114 | Quantile pinball and joint ES residual | Supports forecast diagnostics without treating a residual as a proper score |
| M115 | Full-panel drawdown ledger with right censoring | Makes recovery and unresolved loss episodes visible |
| M116 | Accessible confidence/window controls and aggregate JSON export | Enables reproducible client-side exploration |
| M117 | Independent campaign grid, alias and hash-chain reconciliation | Detects hidden trial-grid inconsistencies |
| M118 | Recompute logged metrics and trade-cost identities from return matrices | Separates reported arithmetic from scientific validity |
| M119 | Cross-file holdout/protocol/count and replay receipt verification | Detects metadata inconsistencies before release |
| M120 | Full corrected synthetic equities replay, receipted and independently reconciled | Tests whether historical rankings change after label-safe correction without claiming a new untouched holdout |

## Evidence and limits

- The real-equity vendor audit surfaced a one-day mismatch: prior panel ends 22 December, latest membership snapshot 21 December. A later coverage attestation or a shorter evaluation window is required. No real panel was rebuilt. The offline fixture builder tested manifest and sidecar registration.
- For 1,008 synthetic multi-asset observations, Tech versus Healthcare block lengths 5/10/20 (100 draws) gave a descriptive interval envelope -0.37047 to +0.30153, with leave-block influence -0.10460 to +0.05323. These are not efficacy estimates.
- Walk-forward allocation witness: three public synthetic panels, three methods and three specified cost rates, 27 replays, 120 warm-up plus 120 held-out observations and four rebalances. At 10 bps, final NAV ranges: crypto 0.572486–0.607098; equity 1.102169–1.102638; multiasset 0.970842–1.076735.
- Exploratory graph witness: 4,900 sampled synthetic nodes, 125 induced edges, 628 known training nodes, 150 development and 330 test nodes. One logistic and one one-epoch GCN run resumed successfully without repeating completed pairs. Logistic development-selected threshold 0.8, pooled F1 0.4746; GCN threshold 0.5, pooled F1 0.2210. Small induced graph only; no full Elliptic or registered H3 claim.
- New portfolio API endpoints pin exact canonical synthetic panel SHA-256 digests. Python/TypeScript agreement and an actual browser control/dataset switch/JSON download were verified. No new public market data or live transactions were added.
- Historical campaign audit: synthetic equities and crypto 432 logged trials, 576 saved configurations; real equity and real CryptoCompare crypto each 216 logged, 288 saved configurations. Maximum recomputed metric errors below 5.2e-8; historical drawdown is diagnostic only. These results remain historical, not revalidated model skill.
- M120 completed on the frozen revision 0963a38 with a reopened synthetic holdout and corrected label-safe development bounds. The raw replay remains local with its original bytes: the frozen runner has a legacy misleading holdout note that is corrected in the subsequent source, not silently rewritten. See the audit below; no historical public snapshot has been overwritten.

## Integrated verification

554 local tests passed (8 dependency/runtime warnings); Ruff passed. Three Node runtime contracts, Python/TypeScript parity, browser smoke, 10 static pages and the base-path asset gate passed. Both source and built public data receipts match all 323 committed JSON files (288 runs, 24 risk records, three panels; unchanged digest ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418). Hosted CI is separately checked after publishing.

## M120 completed full synthetic equities replay

Pinned revision 0963a38233560b85348a9548a93c924a64b7d9aa. Runtime 1,331.094 seconds, return code 0.
Receipt SHA-256 97c23455ac26dce7a9755f90ae40d3ac3b6010b03ebdddd0b68793a6e1453f2f;
154 output files verified, and current input bytes match the recorded plan. It is a legacy v1 receipt, not a post-run source-check v2 receipt.
216 new logged trials (648 penalized including 432 previous trials), 288 saved configurations, 144 lab runs, 1,158 evaluation days, exact baseline aliases and independently recomputed arithmetic with maximum absolute errors below 3.8e-8. Trial chain head 20dd9afab8aef66891d5a8c5a2b95e116cd507c955c86ba4e986943f98922ddc.
Five development label starts at the holdout boundary were excluded; development evaluation dates 2021-02-04 through 2025-07-14. Reopened synthetic holdout 2025-07-22 through 2026-12-31, not a previously untouched real-world holdout. The futuristic endpoint is synthetic, not observed future market returns.

| Reading | Historical synthetic | Corrected synthetic |
|---|---:|---:|
| H1 seed 42 net Sharpe difference (LightGBM minus ridge) | -2.03644 | -2.01846 |
| H1 95% paired interval | [-2.96512, -1.15539] | [-2.93207, -1.14734] |
| H2 mean LightGBM random-fold inflation | +2.09245 | +1.80719 |
| H2 across-seed interval | [1.52473, 2.66017] | [1.09821, 2.51617] |
| Best honest model | Momentum | Momentum |
| Best honest mean net Sharpe | 1.57157 | 1.55896 |
| SPA consistent p | 1.0 | 1.0 |
| DSR | 6.38478e-13 | 4.25837e-24 |
| DSR/SPA gate | FAIL | FAIL |

Matched-calendar descriptive comparison: 1,156 dates (2021-02-08 through 2025-07-14), 216 distinct configurations, 72 duplicate baseline aliases omitted; largest absolute matched Sharpe change +0.72181 for LSTM survivor-universe random-fold zero-cost seed 44. The corrected synthetic decision directions and best-honest model are unchanged for H1/H2 and the gate. This is not a causal explanation because both training boundaries and fitted models differ. The reported legacy bootstrap tail fraction is not a null-centered p-value.

The audit found the frozen runner's known misleading "real-data" holdout note. The campaign summary and both input receipts explicitly identify synthetic data; a subsequent source fix corrects this note. The original receipted output is retained unchanged and is not being published as new real data or used to replace the old public results. Full corrected real-equity and crypto benchmark and registered full graph replays remain future research.
