# QuantAI sixth extension: M201–M240

**Date:** 25 December 2026. Starting revision: c604ac5. Continues [M161–M200](extension_200_milestones.md).
Scope: methodological sensitivity, experimental reproducibility, secure offline product resilience and local research. No live trading, operational AML claims, investment advice, separate paid resources, or independent prospective validation.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M201 | Complete trailing cutoff-only price-peg proxy with four states | Distinguishes incomplete evidence from a price behavior proxy |
| M202 | Support counts, closed price band and future-mutation gate | Makes temporal classification assumptions reproducible |
| M203 | Three predetermined nested eligibility policies | Quantifies consequences of uncertain asset classification |
| M204 | Monthly/member-day overlap and entry/exit churn | Measures universe-selection instability |
| M205 | Separate planned/observed/liquidity day accounting | Distinguishes eligibility and data availability |
| M206 | Full local aggregate peg-proxy policy audit and source fingerprint | Tests real ingestion sensitivity without declaring definitive taxonomy |
| M207 | Exact input/config/source/runtime checkpoint identity | Prevents incompatible experiment reuse |
| M208 | Atomic same-directory fsync/replace and advisory single-writer lock | Protects local progress from partial writes |
| M209 | Fixed 12-unit expected grid, budget and checksum validation | Prevents duplicate or unintended experiment units |
| M210 | Strictly chronological purged one-bar label boundary | Prevents fit/validation leakage |
| M211 | Reuse only completed units without refitting or new trial counts | Makes interruption recovery honest |
| M212 | Independent resumed/uninterrupted byte-parity study | Enables reproducible bounded experiment continuation |
| M213 | Predeclared 12-hypothesis matched tail-model family | Prevents post-test family selection |
| M214 | Null-centered paired circular-block test with explicit ties/degeneracy | Supports dependence-aware approximate inference |
| M215 | Holm across all 12 primary tests, unsupported tests conservative | Controls multiplicity conditionally on valid marginal p-values |
| M216 | Fixed block-length and additive-shift sensitivity | Exposes assumptions without selecting favorable sensitivity |
| M217 | Mean/standardized effect and basic intervals | Separates statistical from economic meaning |
| M218 | Strict aggregate risk-family CLI with source/protocol digests | Enables reproducible negative results |
| M219 | Predeclared feature-only unweighted/balanced logistic and shallow tree | Compares minority-class strategies fairly |
| M220 | Fixed disjoint fit/calibration/policy/test windows | Prevents test-driven model selection |
| M221 | Review-budget curves at 1, 5, 10, 20 per step | Reflects finite review resources |
| M222 | Pooled/per-step exact descriptive unknown-label bounds | Avoids falsely treating unknown labels as negatives |
| M223 | Ranking-capacity versus threshold miss decomposition | Identifies why review effectiveness fails |
| M224 | Paired repeated-seed synthetic/real bounded CLI | Enables transparent failure analysis without restricted row exports |
| M225 | Strict UTF-8 JSON object, duplicate/nonfinite/depth/node/length admission | Protects API from misleading and invalid inputs |
| M226 | Content-Length, media/encoding, streamed size and query checks | Protects against ambiguous or oversized framing |
| M227 | Bounded process-local concurrency and response buffering | Prevents unbounded concurrent numerical work |
| M228 | Sanitized internal/numerical errors and stable code/version headers | Reduces path leakage and operational ambiguity |
| M229 | No-store private responses and revalidating public ETags | Preserves privacy and synthetic response identity |
| M230 | Local dependency readiness and actual Lambda adapter/concurrency witnesses | Improves deployment diagnostics and resilience |
| M231 | Pinned actual M120 corrected replay evidence in dashboard | Distinguishes historical demonstration and completed replay |
| M232 | Four evidence classes and explicit prospective-unvalidated status | Protects readers from overstated validation |
| M233 | Immutable milestone register/source links and receipt identity | Enables independent inspection |
| M234 | License/source restrictions and methodological limitations | Clarifies distribution and research boundaries |
| M235 | Accessible filter/details and local reproduction controls | Makes research evidence navigable |
| M236 | Verified links, downloadable/copyable steps and real browser smoke | Supports independent reproduction |
| M237 | Exact Git-tree hygiene, path and artifact size policy | Prevents publishing raw data, model weights and environment files |
| M238 | Verify exact Git object bytes against public catalogue + bundle; flag missing license | Makes release evidence auditable |
| M239 | Offline clean-checkout CLI admission smoke and actual help fixes | Detects reproducibility failures before release |
| M240 | Full corrected synthetic crypto campaign, source and receipt independently reconciled | Measures ranking and conclusion sensitivity to corrected protocol on reopened synthetic data |

## Evidence and limitations

- Full read-only peg-proxy audit: 2,258 local CSVs, 111 complete-bar sources, 110 canonical candidates, 113 decisions (2017-01-01–2026-05-23), 12,430 candidate-months: 858 peg, 7,212 nonpeg, 285 ambiguous, 4,075 unknown. Strict 90 complete prior calendar days, ±5% USD 1 band, >=90% peg or <=10% nonpeg; intermediate/insufficient support explicitly ambiguous/unknown. Of rank-eligible observations, 857 peg, 7,211 nonpeg, 285 ambiguous and 92 unknown. Policy comparison: include all 4,290 asset-months/94 assets/481 peg selected, 130,214 planned and observed days, 11 zero-volume days; exclude peg proxy 4,279 asset-months/92 assets, 129,879 planned/129,867 observed days, 12 missing, 29 zero-volume, monthly/member-day Jaccard .81148/.80038; conservative supported nonpeg 4,242 asset-months/83 assets, 128,753 planned/128,741 observed, 12 missing and 29 zero-volume, Jaccard .74721/.73592. Source-vintage uncertainties remain. Price behavior is not verified issuer stablecoin taxonomy; none of these are investment performance estimates. Registered defaults/data unchanged.
- Resumable model study: 3 synthetic panels ×2 fixed models (historical mean/ridge) ×2 chronological PWF folds, 12 units. Fixed 360-row prefix, one-bar labels, four features. Run completed 3 units then resumed all 12 without refitting; receipt 9187fd84c74a1f9f7f5e3c66ee6c2b3d8a483d960326544e2ddf7065c9166d8d, byte-identical interrupted/uninterrupted fixture. Hashes detect accidental corruption, not adversarial coordinated rewriting. Unit-level local resume only, no distributed lock.
- Tail-model inference: 12 predeclared tests, primary block 10, sensitivity blocks 5/10/20, 1,999 draws seed42, same 888 OOS dates per panel, historical vs EWMA FZ0, positive-ES gate. All 12 mean scores favored EWMA, but smallest unadjusted p=.0235, smallest Holm adjusted p=.282 (all .282–.498), none rejected. Aggregate report hash f628ec249218fadae124b047db44d8e6c4da12c03ef5d17361acebf331fe9038. Null-centered circular-block test is approximate and assumes representative blocks/weak dependence; additive conditional shifts do not estimate prospective power or market skill.
- Bounded AML comparison: 9 real and 9 synthetic fixed model-seed pairs sampled 4,900 nodes each; no degree or edge feature in these baselines. In real post-drift k=10, all nine raw/calibrated/gated queues reviewed zero known positives; at k=20 raw/calibrated both logistic variants reviewed exactly one known positive per seed, denominators 8/3/4; gated yields 1/1/0. Shallow tree at k=20 raw/calibrated expected selected known positives 0/.123626/0, gated all zero. Ranking capacity is dominant k=10 failure and threshold gating excludes some k=20 positives. Unknown labels remain uncertain; this does not modify registered H3 or establish operational performance.
- Pinned release preflight for c604ac54767d14fc8a225228a39ef8fad8f33f79: 572 tracked files, 11,687,457 bytes; all 323 committed Git object bytes exactly match public receipt ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418; bundle 387ed5852ee34d51906535ab43d3cfd2617d1ab01ffbab635268151574c4fcee records all 200 prior milestones. Root LICENSE/COPYING absent despite metadata declaring MIT. Legal terms not changed; data-source commercial-use restrictions remain. Actual clean-checkout help smoke detected that execution CLI did not implement --help and portfolio CLI relied on import context; these are fixed. Full new-revision clean smoke is checked after publication.
- M240 completed separately on frozen c604ac5 corrected label-safe protocol, 648 prior trials counted, reopened synthetic holdout. Existing public snapshot remains unchanged; see the completed audit below. This is not a real-market or new untouched holdout experiment.

- API 184 local tests passed (34 new, 150 prior). Strict UTF-8/duplicate field/nonfinite JSON, 16 KiB body, 4 KiB query, depth/node/string limits, process-local 4 concurrent POSTs and 8 MiB response buffer, 429 retry and 503 failure mapping; approved-panel readiness and actual local Mangum API Gateway v2 success/rejection. Private/no-store for POST/errors/health, immutable snapshot revalidation retained. No distributed auth/rate limiting claims.

- Research evidence UI: all 19 pinned file links independently verified at c604ac54767d14fc8a225228a39ef8fad8f33f79, 200 consecutively documented milestone rows, exact M120 metrics and receipts, explicit source-specific commercial restrictions and four evidence classes. Hidden 390px Chrome verified offline class filtering, native keyboard details, byte-identical reproduction plan download, historical notice and no audit-panel horizontal overflow.

## M240 full corrected synthetic crypto replay

Frozen revision c604ac54767d14fc8a225228a39ef8fad8f33f79. Runtime 487.922 seconds, return code 0.
Receipt SHA-256 4c14f1149e0ea349925e202f23b4e87bb4f749e2e3dd5ed729d053c7aec9ed8c;
154 outputs verified, input bytes unchanged, post-run source revision and lock unchanged (v2 receipt).
216 new logged trials; 864 including 648 prior trials; 288 saved configurations, 144 lab runs. Exact baseline aliases and all logged metrics independently reconciled (max absolute error <3.6e-8). Trial chain head 9f5b041b5875c5f179d960eaf2f3c2437c5df663391cfbfde685ba14f2794bbb. Audit warnings: none.
1,073 evaluation days, 2022-07-20 to 2025-06-26; five boundary starts excluded. Reopened synthetic holdout: 2025-07-02 to 2026-12-31 (548 simulated observations).

| Reading | Historical synthetic | Corrected synthetic |
|---|---:|---:|
| H1 seed 42 LightGBM minus ridge Sharpe | +0.16401 | -0.00666 |
| H1 interval | [-1.22513, 1.50810] | [-1.40529, 1.38096] |
| H2 mean LightGBM random-fold inflation | +3.08112 | +2.67525 |
| H2 across-seed interval | [2.37764, 3.78460] | [2.12146, 3.22905] |
| Best honest model | 1/N | 1/N |
| Best honest mean net Sharpe | 0.17411 | 0.05146 |
| SPA consistent p | 1.0 | 1.0 |
| DSR | 8.72481e-23 | 8.96090e-12 |
| DSR/SPA gate | FAIL | FAIL |

Matched-calendar descriptive comparison: 1,071 dates from 2022-07-22 to 2025-06-26, 216 distinct configurations and 72 baseline aliases excluded. Largest absolute matched Sharpe difference +1.11336, LSTM PIT random-fold zero-cost seed 44. H1 point estimate crosses zero but both intervals contain zero; H2 inflation remains positive, the best honest model and significance gate remain unchanged. Accounting and byte identity are not scientific validation or a new untouched test. Source is the synthetic 50-pair panel, not the new local real-Coin-Metrics selection-sensitivity panel.

Full real-market corrected campaigns and the full registered graph replay remain separate future experimental work. No public trend, dataset or benchmark artifact was replaced.

## Integrated verification

783 final local tests passed (8 dependency/runtime warnings), Ruff passed, six Node contracts, Python/TypeScript parity, all 10 static pages, hidden mobile Chrome and the base-path/public-data gate passed. The CI preflight enforces the exact pinned Git tree and CLI smoke, independently of working-tree transforms. Hosted CI is checked after publication.
