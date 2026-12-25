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
| M120 | Full corrected synthetic equities replay | **In progress at this checkpoint**; tests whether historical rankings change after label-safe correction |

## Evidence and limits

- The real-equity vendor audit surfaced a one-day mismatch: prior panel ends 22 December, latest membership snapshot 21 December. A later coverage attestation or a shorter evaluation window is required. No real panel was rebuilt. The offline fixture builder tested manifest and sidecar registration.
- For 1,008 synthetic multi-asset observations, Tech versus Healthcare block lengths 5/10/20 (100 draws) gave a descriptive interval envelope -0.37047 to +0.30153, with leave-block influence -0.10460 to +0.05323. These are not efficacy estimates.
- Walk-forward allocation witness: three public synthetic panels, three methods and three specified cost rates, 27 replays, 120 warm-up plus 120 held-out observations and four rebalances. At 10 bps, final NAV ranges: crypto 0.572486–0.607098; equity 1.102169–1.102638; multiasset 0.970842–1.076735.
- Exploratory graph witness: 4,900 sampled synthetic nodes, 125 induced edges, 628 known training nodes, 150 development and 330 test nodes. One logistic and one one-epoch GCN run resumed successfully without repeating completed pairs. Logistic development-selected threshold 0.8, pooled F1 0.4746; GCN threshold 0.5, pooled F1 0.2210. Small induced graph only; no full Elliptic or registered H3 claim.
- New portfolio API endpoints pin exact canonical synthetic panel SHA-256 digests. Python/TypeScript agreement and an actual browser control/dataset switch/JSON download were verified. No new public market data or live transactions were added.
- Historical campaign audit: synthetic equities and crypto 432 logged trials, 576 saved configurations; real equity and real CryptoCompare crypto each 216 logged, 288 saved configurations. Maximum recomputed metric errors below 5.2e-8; historical drawdown is diagnostic only. These results remain historical, not revalidated model skill.
- M120 is a separate frozen-revision full synthetic equities campaign (0963a38), with a reopened synthetic holdout and corrected label-safe development bounds. Its output is deliberately excluded from published results until complete, receipted and audited; the frozen runner has a legacy misleading holdout note that is corrected in this extension's source, not silently rewritten in its historical replay.

## Integrated verification

554 local tests passed (8 dependency/runtime warnings); Ruff passed. Three Node runtime contracts, Python/TypeScript parity, browser smoke, 10 static pages and the base-path asset gate passed. Both source and built public data receipts match all 323 committed JSON files (288 runs, 24 risk records, three panels; unchanged digest ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418). Hosted CI is separately checked after publishing.
