# QuantAI eighth extension: M281–M320

**Date:** 25 December 2026. Starting revision: e9c2ca3. Continues [M241–M280](extension_280_milestones.md).
Scope: source-uncertainty disclosure, post-hoc synthetic robustness, local reproducibility and safe research workflows. No live trading, operational AML claim, independent market validation or separate paid resources.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M281 | Strict provider-declared adjusted-basis eligibility versus unknown basis | Prevents vendor value agreement from being misrepresented as provenance |
| M282 | Same-spell, same-source adjacent-session conflict policy | Avoids silently bridging instruments or missing dates |
| M283 | Neutralize, retain and omit fixed conflict sensitivity variants | Separates unresolved corporate-action assumptions |
| M284 | Exact policy calendar/member-day/asset coverage | Quantifies under-support instead of fabricating complete panels |
| M285 | Fixed vendor sample matched intervals and disagreement distribution | Makes cross-source uncertainty inspectable |
| M286 | Read-only aggregate admission sensitivity with actual isolated reconstruction | Prevents invalid real-data campaign promotion |
| M287 | Exact complete receipt and trial grid admission for both synthetic campaigns | Ensures post-hoc comparison uses intended frozen evidence |
| M288 | Same-date, paired seed-specific strategy comparisons | Avoids treating repeated fits as independent market periods |
| M289 | Null-centered synchronous paired circular-block bootstrap | Provides approximate serial-dependence-aware sensitivity |
| M290 | Fixed eight-contrast family and Holm per block length | Prevents selective significance reporting |
| M291 | Annual/causal regime slices, leave-block influence and accounting | Exposes dependence on time periods and cost assumptions |
| M292 | Aggregate-only actual reproducible post-hoc comparison CLI | Preserves old registered decision evidence |
| M293 | Training-only finite scenario ambiguity set with joint-row block draws | Makes stress assumptions transparent |
| M294 | Bounded minimax expected-shortfall LP and independent residual check | Tests numerical feasibility and objective identity |
| M295 | Matched historical-minimum-ES versus minimax-ES rolling policies | Separates training robustness and held-out outcome |
| M296 | Concentration, target turnover and held-out support breaches | Reveals model support and diversification limitations |
| M297 | Fixed paired block intervals on matched net returns | Describes uncertainty without tuning a winner |
| M298 | Eighteen actual synthetic policy/cost paths with repeatable aggregate receipt | Enables reproducible robustness testing |
| M299 | Primary feature documentation and explicit anonymous-feature provenance caveat | Distinguishes source description from issue-time proof |
| M300 | Predeclared degree/local-prefix/all-feature input views | Measures sensitivity to potentially noncausal supplied features |
| M301 | Same fit/calibration/policy/test clocks and repeated fixed samples | Avoids heldout selection |
| M302 | Temporal calibration/ranking support by feature view | Reveals post-regime deterioration |
| M303 | Fixed review-budget unknown-label bounds and known outcome comparisons | Enables label-aware policy interpretation |
| M304 | Bounded synthetic/real aggregate evidence and fingerprint | Preserves restricted graph rows and registered H3 |
| M305 | Strict caller-pinned canonical OpenAPI bytes, version and inventory admission | Prevents incompatible or tampered contract use |
| M306 | Typed canonical route allowlist and deterministic bounded request recipes | Gives researchers validated requests without arbitrary destinations |
| M307 | Response schema/version/ETag/correlation and synthetic provenance validation | Makes client response identity auditable |
| M308 | Bounded read-only retry advice with response-recipe binding | Avoids unsafe automatic action |
| M309 | Digest-only aggregate receipt, JSON/CSV economic witness parity | Supports reproducibility without raw request/response content |
| M310 | Actual local contract→recipe→response→receipt end-to-end witness | Makes clients reproducible without external calls |
| M311 | Versioned portable recipe with exact panel and engine fingerprints | Makes reproducible settings shareable |
| M312 | Verify actual bounded streamed panel bytes with WebCrypto SHA-256 | Rejects altered static inputs before calculation |
| M313 | Strict bounded object-only import and duplicate/prototype/unknown/version rejection | Protects client state |
| M314 | Portable copy/download/file/paste and old-to-new preview | Supports independent experimentation |
| M315 | Explicit apply, stale/mismatched panel gate and reset | Prevents unintended application or result mismatch |
| M316 | Deterministic aggregate export with recipe and actual offline roundtrip | Tests usable reproducibility rather than static UI claims |
| M317 | Exact lock parsing and platform-marker-aware admission | Distinguishes applicable versus inactive dependencies |
| M318 | Installed version and default metadata-edge reconciliation | Detects environment drift without installing packages |
| M319 | Deterministic aggregate dependency inventory and source hashes | Makes runtime provenance inspectable |
| M320 | Actual Windows environment audit and compatibility distinction | Detects exact-lock reproducibility gaps without disrupting the working environment |

## Actual quantitative evidence

- Equity isolated reconstruction: **strict verified-declared adjusted-basis eligibility: zero rows, assets, sessions and member-slots**. All 1,728,300 rows unverified (1,687,418 legacy Yahoo; 40,882 archive adjustment claims). Broad coverage 1,295,574/1,390,433 historical member-session slots (93.1777%), 94,859 missing, 720/773 assets, 2,758 observed sessions. 1,294,847 eligible same-spell/same-source adjacent endpoints before conflict policy. Nine flagged conflicts eligible; two identity seams excluded. Neutralize gives nine zero returns, original unrounded source returns on those nine mean .09762168, max absolute .61218350; omit leaves 1,294,838 eligible returns without bridging. Strict variants have zero eligible conflicts/returns. Fixed seed42 sample of 40 candidates: 18 matched assets, 60,588 same-spell intervals, one excluded identity transition, 60,587 eligible; 7,568 paired, 41,962 primary-only, 2,814 secondary-only, 8,243 neither. Paired absolute gap median 8.345e-6, p90 5.016e-5, p95 7.907e-5, p99 .000173626, max .0803281, one >5 percentage points. Price agreement is not adjustment authenticity; a strict real equity backtest is under-supported. No historical source file or registered outputs changed.
- Post-hoc robustness using two pinned full corrected synthetic replay receipts, 1,158 equity and 1,073 crypto dates, fixed honest 5bps PIT comparisons, seeds 42/43/44 paired and not pooled as independent market dates. Eight H1/H2 contrasts, synchronous null-centered block resampling 999 draws at predetermined 5/11/21, Holm within each block-length family. At 11 bars equity H1 mean gap -2.13, interval [-2.96,-1.39], Holm .008; crypto +.20 [-1.17,+1.65], Holm 1.0. LightGBM random-fold minus purged-walk-forward +1.81 equity and +2.68 crypto, Holm ~.008. Ridge crypto +.92 nominal .04 but Holm .21. Others inconclusive at 11. Annual/causal volatility and 63-bar leave-block influence reported; gross/net/cost identity checked. Aggregate receipt d31a6660ccb0f5840ab0e03dd62fb591c292451bff9a9243801ad2981992bc70. Conditional on frozen fitted outputs; no refit or prospective claims. Block sensitivity lengths are not a single jointly corrected family across lengths.
- Robust allocation: all three pinned synthetic panels, historical-min-ES versus minimax-ES, 120 training/120 OOS, four rebalances, alpha .95, bounds [0,.4], costs 0/10/25bps; 18 paths and 24 LPs with exact feasibility/objective checks. At 10bps classical vs robust NAV: crypto .737142/.632784, equity 1.106622/1.097705, multiasset 1.100125/1.096709. Worst-family ES reduction nonnegative in training, but all three robust OOS NAVs lower and all nine 10bps block intervals contain zero. Support maximum-loss exceedances 0/0 crypto, 2/2 equity, 3/3 multiasset. Aggregate receipt db7fa6df8ae1135a8f2f3454122ed7f0d3c590df0536a7c54fd15c964ca9e786. Training resamples/reweighting preserve empirical support and cannot guarantee OOS robustness.
- Dependency inventory: actual Windows Python 3.12.10, active 93 pins, 81 exact, 12 version drift, 19 inactive platform packages (Linux CUDA/Triton), 132 active metadata edges, no missing/unsatisfied metadata edges. Local pip check reports no broken requirements. Drift pinned → installed: FastAPI 0.168.3→0.168.1; filelock 4.7.0→4.2.4; Hypothesis 6.177.1→6.177.0; MarkupSafe 3.0.4→3.0.3; opentelemetry-api 1.46.2→1.46.1; platformdirs 4.16.0→4.15.1; python-discovery 1.9.15→1.9.14; Ruff .17.8→.17.7; SCS 3.4.0→3.3.2; Starlette 1.11.2→1.10.0; Torch 2.16.0→2.15.0+cpu; virtualenv 21.19.0→21.18.1. Inventory hash 3036273ba6a020a20692ea877c12f82837d3fe3d92079fe00709b4177b948f27. No exact-lock reproduction claimed, no packages changed, no vulnerability scan. Default metadata graph does not recursively resolve optional extras or verify wheel/ABI authenticity.

- Feature-provenance witness: primary [Weber et al. (2019), Elliptic paper, sections 2.1.2–2.2](https://arxiv.org/pdf/1908.02591), describes 166 features including time, 94 designated local and 72 neighbor aggregates. Loader stores time separately, and a 32-row internal local CSV→Parquet witness (167 CSV columns including ID/time) verified f0–f164 ordering/identity/time/values with no emitted rows. Source-aligned real non-time local prefix f0–f92 vs 72 tail f93–f164; local-designation is not issue-time provenance, and same-step graphs span an interval. Synthetic prefix 12/23 is labelled heuristic. Across 24 bounded experiments (4 views×3 seeds×2 datasets, 4,900 nodes per sample), strict-prior degree was entirely zero in real sample, yielding only fractional uniform tie baselines .8/.3/.4 at post k10. Snapshot degree nonzero only 329/301/276 nodes, expected yields .85867/.30842/.25. Real designated prefix and all 165 both yielded zero known positives at k10 each seed. Prefix improved Brier relative to all features but lower mean known AP .03782 vs .06438, no improvement in known top10 yield. Synthetic prefix/all zero top10 known post. Supplied-feature and snapshot degree timing limitations remain; no registered H3 or operational claims.

- Packaging is now explicitly declared as a direct dependency (already locked at 26.4). Only the declaration and lock provenance comment changed; exact package-version pins and installed environment unchanged. Post-declaration inventory hash ed36a72a695cf431674aeef9371848a5ed21e5f9ff9a5481f1b45d642d306009; 81 exact and 12 drift unchanged. Working lock SHA-256 98dea7803a5c0d4ae7a319c0e5f326636d6a6e0555476557cf7dd7de6a3b9065 (byte identity includes line endings), project metadata SHA 5b224c71b34d84d8e75e5abe102478a5b9ce0f931f2dd499db4fdeece31d0f78.

- Offline API client 47 new tests passed. Strict caller-pinned canonical OpenAPI v3.1 and 0.1.0 contract, allowlisted GET and 15 research POST routes, typed body validation, sorted query/path/URL, deterministic request fingerprint; response API/version/UUID/cache/ETag/synthetic panel/witness digest, bounded two-attempt advice only for valid 429/503, no automatic retries. Receipt stores only route template, digests, byte counts, server request ID/status, never raw request/query/response or credentials. Local TestClient JSON and CSV economic witness digests match; no external/live request.

- Portable workbench recipe binds all three committed synthetic panel SHA-256/byte counts plus canonical engine source hash a0b92b57…16cd8, stream-verifies actual static bytes with WebCrypto, caps import at 8 KiB, rejects hostile keys, versions, invalid numbers and mismatched hashes. Mobile 390px Chrome verified real download and local file import, offline keyboard apply, unchanged preview until explicit apply, byte-identical aggregate JSON, mismatch/reset behavior, and refusing same-length altered panel bytes. 42 scoped Python web tests, TypeScript, Node and static build passed.

## Integrated verification

Full local run: 929 tests passed; one static string assertion observed the in-progress recipe UI before the final wording change. Re-running the final recipe integration tests passed all six; together the 930 test cases have been verified across the full and targeted runs. Ruff, eight Node contracts, TypeScript, all 10 static pages, hidden mobile Chrome and exact built public-data/base-path receipt passed. Final hosted CI separately checks the complete published tree.
