# QuantAI fourth extension: M121–M160

**Date:** 25 December 2026. Starting revision: 06c42d3. Continues [M81–M120](extension_120_milestones.md).
This register describes engineering and bounded exploratory tests. It does not imply real trading, actual mining, operational AML performance, prospective financial skill, or eligibility for investment.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M121 | Strict crypto source IDs, chronological keys and actual volume observations | Prevents arbitrary or fabricated source data |
| M122 | Deterministic source priority and pre-study duplicate/stable classification | Prevents future-series longevity from deciding historical identity |
| M123 | Complete lookback and deterministic point-in-time monthly ranking | Reduces eligibility and ranking leakage |
| M124 | Separate planned and observed membership with missing-day gaps | Distinguishes data availability from ex-ante eligibility |
| M125 | Canonical source-lineage rows and before/after source hashes | Makes prices and unit conversions auditable |
| M126 | Offline bounded builder, sidecars and reproducible output manifest | Enables controlled data builds |
| M127 | Aligned long-only target and causal one-bar execution schedule | Avoids same-bar execution look-ahead |
| M128 | Prior-known eligibility and explicit missing-mark policy | Prevents future missing returns from deciding fills |
| M129 | Per-asset participation, global turnover and cash-funded fill caps | Exposes capacity and leverage assumptions |
| M130 | Nonlinear square-root impact, separate spread and fee | Models liquidity-friction sensitivity |
| M131 | Reconciled request/fill/cost/positions/cash/NAV ledger | Detects accounting inconsistencies |
| M132 | Fixed-policy liquidity-cap comparison | Makes capacity assumptions experimentally comparable |
| M133 | Prior-only historical versus normalized zero-mean EWMA Gaussian tail forecast | Enables a transparent model baseline |
| M134 | Joint FZ0 VaR/ES scoring within positive ES domain | Compares joint tail-model forecasts under stated assumptions |
| M135 | Exact iid/exchangeable coverage and clustering checks; tie gate | Clarifies calibration evidence and its assumptions |
| M136 | Date/loss/horizon-matched paired FZ0 block bootstrap | Reduces inappropriate unmatched forecast comparison |
| M137 | Additive stress scenario P&L in explicit currency units | Explains exact hypothetical portfolio loss |
| M138 | Fixed-settings benchmark on all three synthetic panels | Makes risk comparison reproducible |
| M139 | Development-only monotone probability calibration with support gates | Avoids test-label optimization |
| M140 | Brier, clipped log loss and reliability-bin support | Measures probabilistic reliability rather than F1 alone |
| M141 | Fixed per-time review budgets and boundary-tie expectations | Reflects bounded review resources |
| M142 | Pre/post temporal regime support and performance | Exposes temporal degradation |
| M143 | Sharp descriptive precision/recall bounds for unknown labels | Avoids treating unlabeled cases as innocent |
| M144 | Paired time-group rankings and bounded policy-audit CLI | Enables transparent temporal comparison |
| M145 | Physical daily energy, uptime, active and idle load/cost ledger | Reconciles power, energy and cash units |
| M146 | Deterministic dated tariff schedules and explicit upfront capex | Models tariff shocks transparently |
| M147 | Calendar-age hash-rate and efficiency degradation, maintenance | Accounts for hypothetical equipment changes |
| M148 | Discounted cash flow, censored payback and liquidity shortfall | Distinguishes project NPV from reserve survival |
| M149 | Paired common-reward-path scenario deltas and conditional MC SE | Reduces scenario noise under explicit conditioning |
| M150 | Analytically checked 128-path synthetic economic witness | Independently verifies tariff-to-NPV arithmetic |
| M151 | Mine dashboard scenario input contract and unit validation | Reduces misleading or invalid settings |
| M152 | Deterministic client-side operating cost sensitivity | Enables offline exploration of fixed assumptions |
| M153 | Reconciled signed revenue, power and fixed-cost margin bridge | Makes scenario differences independently auditable |
| M154 | Bounded common tariff sensitivity chart and accessible table | Reveals hypothetical operating-cost exposure |
| M155 | Fresh common-seed browser comparison with corrected lagged difficulty and fractional halving | Enables reproducible hypothetical comparisons with distinct path-month and any-loss rates |
| M156 | Aggregate export plus runtime/browser verification | Enables independent reproduction |
| M157 | Strict replay plan/status/completion admission | Detects inconsistent receipts |
| M158 | Independently pinned digest and optional current-input verification | Distinguishes internal consistency from external anchoring |
| M159 | Post-run clean revision and dependency-lock verification | Detects source changes during execution |
| M160 | Exact common-calendar comparison excluding duplicate baseline aliases | Separates matched descriptive change from unsupported claims of causal effect |

## Bounded evidence and limitations

- Crypto offline builder fixtures passed. Stored real_cm panel: 215,245 rows, 79 tickers, 382 old membership intervals, schema and membership checks pass. A restricted replay over previously selected tickers produced 4,229 month selections and 128,378 scheduled and observed days, not an independent full-universe reconstruction. Historical source publication/revision latency remains unverified. Primary observed membership remains a compatibility artifact; future causal studies should use planned membership sidecars. No raw or public data rebuilt.
- Synthetic execution witness: 126 dates, four assets, hypothetical fixed $1m ADV, daily sigma .02, $1m starting cash and 21-bar rebalancing. At participation caps 2%, 10%, 25%, respective terminal NAVs approximately $1.098m, $1.264m, $1.215m and costs $279.76, $902.86, $1313.78. All accounting reconciled; no order-book fill guarantee, borrow/short model, exchange latency or real profitability. Stale marks do not recover via a later price bridge.
- Three synthetic equal-weight panels evaluated using fixed 120-observation training windows, alpha .95, lambda .94, block length 10, 250 bootstrap draws and seed 42, each 888 evaluation observations. Historical-minus-EWMA FZ0 means/conditional descriptive intervals: crypto +.067773 [.009023,.121830], equities +.069463 [-.003752,.158399], multiasset +.041908 [-.009332,.086992]. Historical/EWMA strict hits were 50/51, 56/48, 54/37; no ties. Crypto adjacency p .01615 historical vs .79834 EWMA, unadjusted, not discovery. Uniform -10% stress on hypothetical notional 1000 gives -100 exactly.
- Bounded AML witness: 4,900 synthetic nodes, 125 induced edges, 628 known fit, 150 known development (11 positive), pre test 171 known/629 unknown and post test 159 known/541 unknown. Calibration raw-to-calibrated Brier pre .022660→.031739, post .165537→.142769. Clipped logloss worsened pre .096104→.152937 and post 1.906835→1.925938. At step 43 budget 10, selected 0 known positive, 1 known negative, 9 unknown; possible precision [0,.9], expected recall [0,.81818]. Small exploratory sample only and no H3 change.
- Economic witness: 90 days ×128 common synthetic reward paths, seed 42. Tariff .10→.20 after day 30 yields paired NPV change -$505.44, analytically -84.24 kWh × .10 × 60; hypothetical payback 128/128 vs 123/128, five censored. No liquidity breach in this fixture. No BTC price/difficulty forecasting, tax, financing/resale or actual mining advice.
- Earlier synthetic MineAI replay receipt fingerprint e717ad0b9598f7250cba66735b58938de4aa4a470bca0a4f876d4bea9e177c12 verified against current original input bytes; this historical v1 receipt has no post-run source verification. New v2 checks source and lock after execution. As always, a digest stored separately before later verification is necessary for independent tamper detection.
- Actual historical synthetic equity self-comparison reconciled 1,161 matched dates, 216 distinct configs, 72 excluded baseline aliases, maximum Sharpe delta 0. The comparison is descriptive, not a test of significance or causal identification.

- MineAI browser A/B comparison uses editable validated inputs, stale-export protection and an exact signed component bridge. Five operating scenarios matched the backend formula; deterministic zero-volatility, nonzero prior-return and halving cases matched backend dynamics. Browser RNG is explicitly distinct from NumPy; historical snapshots were not regenerated. Hidden Chrome confirmed actual editing, invalid-input rejection, zero-uptime undefined break-even, parsed downloaded JSON, and reset.

## Integrated verification

638 tests passed (8 existing dependency/runtime warnings), Ruff passed, TypeScript and cross-runtime numerical parity passed, four Node contracts and 10 static production pages built. A separate base-path/public-data receipt gate verifies all 323 unchanged JSON files. Hosted CI is checked after publication.
