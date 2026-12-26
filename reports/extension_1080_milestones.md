# QuantAI twenty-seventh extension: M1041–M1080

**Date:** 26 December 2026 (Nepal). Starting revision: 5a27979. Continues [M1001–M1040](extension_1040_milestones.md). Scope: zero-cost global-market data admission, externally supplied paired return validation, offline simulated order lifecycle, private browser workbench and source-rights routing. No paid services, raw data export, trained market-model claim, user funds, actual orders, broker credentials or live deployment. The existing 323 public historical JSON artifacts remain unchanged.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M1041 | Pin three official local Treasury archives and actual capture receipt | Reproducible source admission |
| M1042 | Strict typed nominal, real and bill rate conventions | Prevents mixed units and false zero values |
| M1043 | Per-series source coverage, structural gaps and historical tenor changes | Exposes data gaps before modeling |
| M1044 | Capture-only versus declared lag-emulation clocks | Prevents hindsight and false historical availability |
| M1045 | Nine same-date slope, spread and bill features | Interpretable macro feature foundation |
| M1046 | Indexed as-of lookup with bounded staleness | Stops stale or unavailable macro values |
| M1047 | Matched US session-proxy and UTC crypto schedule diagnostics | Surfaces cross-market timing differences |
| M1048 | Repeated bounded local aggregate audit and source constraints | Enables independent replication without publishing raw inputs |
| M1049 | Bounded strict private paired daily return CSV schema | Vendor-neutral input to validation workflow |
| M1050 | Explicit gross/net and calendar declarations, date support and gaps | Prevents hidden sorting, imputation or unsupported calendars |
| M1051 | Independent compounded, volatility, Sharpe and drawdown metrics | Makes basic analytics transparent |
| M1052 | Matched active-return, tracking-error and information-ratio calculations | Distinguishes benchmark-relative outcomes |
| M1053 | Fixed cost grid only when gross and measured turnover supplied | Prevents double-cost deductions and invented turnover |
| M1054 | Aggregate-only receipts with explicit unknown provenance | Distinguishes input identity from scientific validation |
| M1055 | Local read-only CLI, opt-in no-overwrite receipt and exact reverify | Portable independent review without uploaded customer data |
| M1056 | Hand oracles and adversarial/CLI tests | Establishes usable numerical and input evidence |
| M1057 | Strict immutable UTC instrument/quote/command models and integer units | Bounded deterministic event admission |
| M1058 | Explicit open, partial, terminal and idempotent order states | Supports safe simulated order lifecycle |
| M1059 | Integer cash, inventory, fee and reservation ledger | Stops silent accounting inconsistencies |
| M1060 | Later-event FIFO simulated fills with supplied limits and capacity | Preserves causality under disclosed execution assumptions |
| M1061 | Notional, exposure, stale data and cancel-only halt controls | Fail-closed simulated risk policy |
| M1062 | Bounded canonical hash-chained local journal and cooperating lock | Detects torn or tampered simulated replay |
| M1063 | Deterministic replay and independently pinned receipt verification | Repeatable, inspectable accounting |
| M1064 | Offline fixture-only broker-neutral interface seam | Separates simulated execution from future legal integrations |
| M1065 | Explicit init, advance, finalize, run and verify CLI | Demonstrates crash/restart route without credentials |
| M1066 | Safe aggregate timeline and exact known synthetic witness | Enables future decision-independent UI inspection |
| M1067 | Browser-local strict CSV parsing and bounded file admission | Enables private bring-your-own-strategy workflow |
| M1068 | Calendar, units and provenance declarations with explicit limits | Reduces false confidence before interpreting charts |
| M1069 | Independent TypeScript paired descriptive metrics | Cross-language transparent analysis |
| M1070 | Conditional cost sensitivity chart with invalid-scenario handling | Helps compare hypothetical friction without double charging |
| M1071 | In-memory-only workflow and aggregate browser envelope SHA | Avoids automatic raw data disclosure or upload |
| M1072 | Native file/drop, synthetic demo, keyboard and reset controls | Accessible customer-facing onboarding |
| M1073 | Print-ready aggregate report and repeatable receipt export | Portable review without private source rows |
| M1074 | Node/Python parity, production build and actual offline mobile test | Verifies end-to-end product behavior |
| M1075 | Exact official ECB archive and capture receipt admission | Adds global FX references without new feed cost |
| M1076 | Per-currency coverage and structural discontinuity audit | Prevents false continuous coverage and fabricated successor series |
| M1077 | Exact fractional cross-rate and reciprocal conventions | Prevents reversed FX valuation or numerical inconsistency |
| M1078 | Capture-only versus local-calendar lag availability and staleness | Separates historical reference dates from observed information |
| M1079 | Adjacent-date bounded return diagnostics, real reruns | Measures support rather than assuming calendar continuity |
| M1080 | Pinned commercial source lineage gate and 100-opportunity roadmap | Prevents restricted-source descendants from being called commercially cleared |

## Evidence and product scope

- **Treasury:** [pilot guide](treasury_macro_pilot.md). 20,016 source records across three tables, 1,039,324 bytes, 30 typed series, nine derived features. Nominal 10y minus 2y: 8,756 jointly supported dates, −108 to 291 bp. Nominal 30y has 995 missing dates. Strict capture-only historical availability zero; retrospective emulation not historical first-published evidence. Seven-day lag/age cap supported 2,160/2,250 US source-date proxies, 1,758/2,250 same-date UTC-midnight, 2,250/3,288 crypto calendar labels. Independent integrated actual repeated Windows stdout 34,783B exact SHA-256 4c35558fdd8341bd8d3770a6115f6dbca04ab3dacab26113fd207c12f64e961a. 21 focused tests. No strategy training or market return join.
- **External returns:** 48 focused tests. Strict bounded ASCII paired CSV, 2–4,096 rows, 256 KiB, strictly ordered dates, finite daily fractional simple returns, declared gross/net and business/calendar annualization, optional one-way turnover. No missing value fill, no cash-flow or exchange holiday validation, no proof of benchmark authenticity or causal performance. Fixed cost bps 0/5/10/25/50 only with gross+turnover; explicitly hypothetical. Zero-RF Sharpe/info ratio null at degenerate volatility; compounded NAV and initial NAV drawdown tests. Exact synthetic sample receipt SHA-256 63c09cdebf4c16cb03b56abd08a289bc18519a7f328f2fc79453524ce50aefab; content b1d78a258fd7b68de5b3f60ed4267bacbf1c9a15cb41b04b6dd836759bf32f71. CLI isolated help and no-replace receipt checks. No customer's data used.
- **Paper simulator:** [guide](paper_replay_guide.md). 18 focused tests. Synthetic fixture file SHA fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a, two actual integrated CLI runs and reverify yielding identical 3,865 byte receipt SHA 3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf and body SHA 609f4ef7249ff4b048a749c4b661790c6273ecd51e9dea8422544f31d8382a20. 18 events, 7 orders, 6 fills, 32 requested lots = 19 filled +7 rejected +6 closed unfilled, no residual open lots. Buy principal 11,900 cents, sell 6,895 cents, fees 38 cents, cash 94,957 cents, 5 held lots, bid-mark NAV 99,807 cents, zero ledger residuals. Cancellation-only halt preserves held inventory. Integer units, no short/margin, no real exchange session assumptions, no actual brokerage API. No user order, live trading or forward fill quality evidence.
- **Web:** 11 valid fixtures, 27 hostile Node controls; 1 Python parity test over 11 valid/25 hostile rows. Browser-specific canonical envelope distinct from native Python receipt; verification compares decoded numerical body, not byte hashes between runtimes. Actual isolated hidden 390px offline browser test with file input, keyboard, malformed/retry drop, print CSS, exact repeat aggregate export, reset, no fetch/XHR/POST or persistent storage changes. Synthetic demo only, no customer data automatically transmitted. The app requires browser-local Web Crypto for receipt hashing.
- **ECB:** actual official ZIP SHA 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd (645,771 compressed bytes; CSV 1,940,471 bytes and SHA c3d85b602f1cea7238dce70095ab5446903dae1373e4eae31959d931fd12b627), capture receipt SHA 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8. Two actual integrated outputs identical SHA 839c45b420347b5cf3eaf5f85c41782aa53a0247accdc22c75c812be4307cb41. 7,165 source weekdays 1999-01-04 through 2026-12-24, 41 currencies, 17 complete. EUR/USD, USD/JPY, GBP/USD, USD/CHF 7,165 matched dates and 7,128 adjacent eligible returns, exclude 36 gaps >4 days; USD/RUB 4,333 joint dates, 4,312 returns, 2,832 missing adjacent, 20 long gaps; EUR/HRK 4,548 joint dates, 4,526 returns, 2,617 missing, 21 long gaps. Zero exact reciprocal violations. Reference rates not execution quotes. BGN ends 2025-12-31, RUB 2022-03-01, HRK 2022-12-30; no silent replacement; ISK internal missingness retained. Capture-only zero before capture; lagged D+1/D+2/D+7 emulations 7165/7165/7161 by capture, no same-day. 19 focused tests. [ECB reference data](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) and [terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html) require attribution, disclosure of modifications and free-source availability; no commercial clearance.
- **Commercial routing and roadmap:** [100 opportunities](commercial_roadmap.md), [source policy](commercial_source_policy.json) pinned SHA aafd67994331e2ce2934cb2ade27deeb730b2e0bdedadd3bf63debdf4693207e. 17 source categories, strict graph closure, reduced synthetic-demo-only candidate, unknown and any restricted or conditional commercial source blocks descendants; all assessments explicitly deny commercial clearance. 16 tests include traversal/malformed/duplicates/cycles, restricted descendants, tampering and sorted policy ordering. No license changed. Existing MIT metadata lacks root license file. SEC two official access paths returned 403 and no data admitted. Binance Vision v1.1 December 21 terms preclude commercial platform use absent enterprise licensing; current existing Coin Metrics local license CC BY-NC. Free access is not a redistribution or commercial right. No valuation or customer traction asserted.

## Commercial use path ahead

Private strategy analytics plus permissioned customer inputs should be the primary product rather than a signal marketplace or guaranteed returns. Offline paper replay is foundational; future real-market data/account eligibility, FX/cash/multi-currency accounting, authentication, trading and commercial licensing require separate validation and explicit approval. Neither this milestone count nor simulations establish valuation.
