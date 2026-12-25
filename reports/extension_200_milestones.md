# QuantAI fifth extension: M161–M200

**Date:** 25 December 2026. Starting revision: 8afe228. Continues [M121–M160](extension_160_milestones.md).
Scope: integrated exploratory research workflows, synthetic scenarios and local audit evidence. No live trading, real mining, operational AML claims or independent prospective validation.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M161 | Validate prior-month-end decisions, clipped eligibility, positive scores, integer ranks and deterministic order | Prevents malformed or future-based monthly selection |
| M162 | Full-calendar planned, observed and positive-liquidity admission matrices | Separates ex-ante eligibility from later data availability |
| M163 | Explicit missing complete-bar and zero-volume interval accounting | Makes execution data gaps visible |
| M164 | Independently recompute monthly rank using only cutoff-available candidate data | Prevents silent selection mismatch |
| M165 | Reconcile observed interval mask against planned and observed intersections | Detects membership-record inconsistencies |
| M166 | Strict source/manifest/lineage admission and actual isolated local rebuild | Detects real ingestion and classification limitations |
| M167 | Exact canonical synthetic panel admission and SHA-256 pins | Prevents substituting incompatible return inputs |
| M168 | Predetermined rebalance and causal rolling volatility with hypothetical ADV | Makes execution assumptions explicit |
| M169 | Predeclared equal/inverse-volatility and three participation-cap scenarios | Supports controlled capacity comparison |
| M170 | Constraint-bind counts, fill/unfilled, stale marks and cost breakdown | Quantifies execution limitations |
| M171 | Aligned NAV, turnover, cost and market P&L reconciliation | Independently verifies scenario attribution |
| M172 | Deterministic aggregate execution-study CLI and receipt | Enables replication without trading |
| M173 | Exact canonical synthetic risk panel hash admission | Enforces reproducible data identity |
| M174 | Fixed historical/EWMA grid over two windows and confidence levels | Prevents test-set parameter selection |
| M175 | Paired FZ0 comparison, coverage and explicit unsupported domain | Clarifies score and inference assumptions |
| M176 | Fixed walk-forward allocator and fee comparison on the same OOS clock | Ensures comparable cost/evaluation conditions |
| M177 | Reconciled stress P&L and drawdown/recovery diagnostics | Explains hypothetical exposure |
| M178 | Reproducible versioned aggregate risk CLI and fingerprint | Supports independent evaluation |
| M179 | Deterministic sampling probabilities, class support and edge retention | Makes bounded graph inclusion assumptions transparent |
| M180 | Disjoint fit/calibration/threshold/test time windows | Prevents test-label model/policy selection |
| M181 | Fixed-budget threshold and expected tie-aware review policy | Models limited review capacity without imputing unknown labels |
| M182 | Predeclared repeated seeds, all retained | Prevents cherry-picked graph samples |
| M183 | Step-matched temporal calibration and policy comparison | Tests performance deterioration |
| M184 | Fingerprinted aggregate-only synthetic and real bounded graph replay | Reconciles evidence without exposing restricted rows |
| M185 | Bounded synthetic joint tail-model API | Makes risk benchmarks reusable |
| M186 | Coverage/stress attribution API | Exposes consistent diagnostics to clients |
| M187 | Hypothetical causal execution capacity comparison API | Lets clients assess friction assumptions without live orders |
| M188 | Daily mining economics API with explicit assumptions | Enables bounded cash-flow scenario analysis |
| M189 | Paired common-reward economics and censored payback API | Makes scenario uncertainty and accounting comparable |
| M190 | Deterministic aggregate export and route bounds | Enables replicable API evidence |
| M191 | Validated local execution workbench scenario controls | Prevents malformed/hypothetical assumptions being hidden |
| M192 | Past-only schedule and signal timing | Makes causality visible |
| M193 | Bounded long-only cash-funded partial-order simulation | Models hypothetical fill constraints |
| M194 | Reconciled cash, NAV, turnover and constraint diagnostics | Makes ledger inspectable |
| M195 | Comparative capacity sensitivity chart and table | Provides actionable research exploration, not trade advice |
| M196 | Reproducible aggregate export and tested browser interactions | Makes workbench independently usable |
| M197 | Strict consecutive milestone register catalogue | Detects duplicate, missing and pending entries |
| M198 | Exact Git-tree public-document inventory and allowlist | Excludes dataset rows, model weights and secrets |
| M199 | Deterministic documentation-only ZIP and manifest | Enables portable reproducibility handoff |
| M200 | Tamper/duplicate/path rejection and actual pinned bundle witness | Verifies release evidence without touching source data |

## Actual bounded experiments and limitations

- Local offline full-candidate reconstruction used 2,258 existing CSV files totaling 189.44 MB, 52.406 s, isolated ignored output. It produced 241,913 canonical rows, 431 observed intervals, 4,290 selection rows, 110 candidates and 94 ever-members, 2017-01-01–2026-05-23; 3,430 calendar days, 130,214 planned/observed member-days, 130,203 positive-liquidity days and 11 actual zero-volume days in one interval. No observed-mask disagreement. Insufficient admissible pre-study observations meant the frozen stablecoin filter dropped zero stablecoins; revised panel can include stablecoin entrants. This is an important limitation, not valid evidence of new trading skill. Original 215,245-row panel remains untouched; no real campaign performed.
- Execution CLI: 3 exact public synthetic panels ×2 predetermined allocators ×3 participation caps, 18 paths of 1,008 bars each. 21-bar rebalance and prior rolling sigma with floor .001; hypothetical fixed $1m ADV. All 18 reconcile; 21 aligned contrast bridges within 1e-6. Independent report digest 1291290d0aa1c6b036c750d79a97fea9a78b5cdac344c5438a69278d56d83bd3. 10% cap equal-weight terminal hypothetical NAV: multiasset $2,248,222.59, crypto $762,425.38, equity $1,436,556.41; costs $11,298.77/$22,050.83/$798.86. These are hypothetical, not capacity or investment forecasts.
- Risk CLI: 12 fixed forecast comparisons and 27 allocation scenarios, 888 OOS observations on each panel; 120 warmup, 30-observation cadence, 30 rebalances. Duplicate report digest 12e2a975c9b039b4da1fcc793d74ea9604dd3d97ba0a13228e3e532d3612fbbf. At 10bps terminal NAV for equal/inverse-volatility/HRP: crypto .622497/.626411/.777635, equities 1.108343/1.111162/1.112167, multiasset 1.741704/1.347525/1.249948. FZ0 is suppressed when ES domain conditions fail; bootstrap is descriptive and no multiplicity-adjusted winner claim.
- AML bounded repeated-seed actual replay: 4,900 nodes per sample, 3 synthetic and 3 real Elliptic seeds, induced edges 118–127 synthetic and 151–180 real. Fit 1–20, calibration 21–27, selection 28–34, test 35–49. At budget 10, all six seeds reviewed zero known positives post-marker despite calibration score improvements. Real mean pre/post Brier deltas calibrated minus raw -0.19508/-0.23534; logloss -1.33094/-1.77065. Synthetic Brier -0.01526/-0.02889; one post logloss worsened +0.24164. Unknown reviews cannot establish true positive yield. No full H3 rerun or operational use.
- Documentation bundle actual witness built from exact published 8afe228627318dfeb7895f35186dd8fe95b47e14. 11 public docs, 159 documented milestones and pending M120, unchanged public data snapshot ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418. Verified bundle digest 3721e7eff8419cac33ba49183b426b054f3763b73cb1ff335c83651aefb29cbd. Strict local catalogue is not independent scientific validation; noncommercial source restrictions still apply.

## Workflow entry points

- `python scripts/audit_crypto_admission.py --help`
- `python scripts/run_execution_study.py --help`
- `python scripts/audit_aggregate_risk.py --help`
- `python scripts/audit_btcx_campaign.py --dataset both --max-nodes-per-step 100 --budget 10` (local data must already exist)
- `python scripts/build_evidence_bundle.py build --revision <full-commit-sha> --out <new-archive.zip>`
- `python scripts/build_evidence_bundle.py verify <archive.zip> --expected-sha256 <independently-stored-digest>`

- New API routes cover pinned synthetic tail comparisons, coverage and stress, bounded capacity (up to 90 observations and 5 cap cases), daily economics (at most 365×512 reward paths), paired economics and aggregate CSV. 31 new TestClient tests include 17 invalid requests, tampered-panel rejection and direct oracle parity. A four-day, 32-path common-reward witness with tariff +0.10 after day one produced analytical NPV delta -25.272. Historic panel admission fails closed when the three new crypto sidecars are absent; verified historical bytes and schema alone do not reconstruct ex-ante eligibility.

- The frozen 8afe228 bundle records M120 as pending at its build date. M120 subsequently completed with receipt and matched-calendar audit; see [the completed third register](extension_120_milestones.md).

- Execution workbench: exact complete-return recurrence matched Python on three hand fixtures for all ledger metrics and request/fill/position matrices. Chrome verified genuine editing, zero-participation baseline, stale export refusal, downloaded JSON, invalid inputs, reset and dataset switching.

## Integrated verification

703 local tests passed (8 dependency/runtime warnings), Ruff passed, five Node runtime contracts, deterministic Python/TypeScript parity, 10 static production pages and hidden Chrome passed. The built base-path asset gate and unchanged 323-file public receipt passed. Hosted CI is checked following publication.
