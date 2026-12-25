# QuantAI tenth extension: M361–M400

**Date:** 25 December 2026. Starting revision: fc6c9ae. Continues [M321–M360](extension_360_milestones.md).
Scope: attested input integration, local development/research recovery, retrospective forecast sensitivity, honest structural drift, portable aggregate evidence and packaged read-only tooling. No live trading/mining, operational AML claims or external distribution.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M361 | Strict content-addressed local capture inventory and explicit instrument/window/member mapping | Prevents source, identity and study-window ambiguity |
| M362 | Deterministic cutoff-available capture selection and revision conflict rejection | Prevents using future revisions silently |
| M363 | Synthetic/caller-authorized source scope isolation | Prevents treating local claims as independent real evidence |
| M364 | Exact per-row lineage and blocked missing-session/member/identity/event bridges | Avoids fabricated returns across discontinuities |
| M365 | Fresh isolated panel/manifest and independent source replay | Enables verified future admissible-data builds |
| M366 | Actual mock build and old-cache rejection witness | Demonstrates strict failure without market-data acquisition |
| M367 | Complete recovered checkpoint/source/runtime/grid admission | Prevents incomplete or incompatible development output promotion |
| M368 | Fresh atomic staged artifact, file fsync and no-overwrite protections | Preserves existing datasets and results |
| M369 | Canonical hash-chained trial log, aliases and aligned development result panels | Makes actual independent trial counts inspectable |
| M370 | Inventory receipt and independent arithmetic/grid/labeled-clock verifier | Reconciles artifact integrity and performance arithmetic |
| M371 | Actual interrupted/resumed versus uninterrupted materialization parity | Demonstrates reproducibility and resume correctness |
| M372 | Explicit no-holdout/no-registered-output gate and prior-trial disclosure | Prevents development evidence being misrepresented |
| M373 | Complete-month BTC data/adjacent return and clock admission | Avoids partial-month and missing-lag errors |
| M374 | Fixed naive/drift/lagged-price/AR1 chronological expanding forecasts | Enables matched retrospective model comparisons |
| M375 | Paired loss, DM, Holm and fixed block-length sensitivity | Controls selective statistical reporting |
| M376 | Fixed cutoff, early/middle/recent and training-origin sensitivity | Exposes timeline dependence |
| M377 | Actual local complete-month Coin Metrics robustness replay | Tests original price hypothesis without overwriting registered H4 |
| M378 | Deterministic aggregate report/receipt | Enables reproduction |
| M379 | Streaming exact source hashes and full graph integrity audit | Avoids raw-node exposure and memory-heavy training |
| M380 | Observed-label coverage and sharp unknown-label prevalence bounds | Explains nonidentifiability under partial labeling |
| M381 | Same-step versus strict-prior edge topology audit | Tests causal availability assumptions |
| M382 | Source-aligned feature group finite/missing/constant support | Makes supplied feature limitations visible |
| M383 | Train-referenced feature distribution shift and before/after marker diagnostics | Distinguishes temporal distribution change from causal onset claims |
| M384 | Actual full synthetic/real structural aggregate CLI | Enables reproducible non-training comparison |
| M385 | Exact reviewed-recipe response receipt and evidence-pin binding | Detects mismatched or tampered metadata |
| M386 | Canonical independently verifiable aggregate result documents | Enables integrity checks without raw response content |
| M387 | Conditional 304 representation lineage bound to earlier 200 receipt | Prevents interpreting empty transmitted body as empty evidence |
| M388 | Comparison only for compatible semantic recipe, contract and provenance | Avoids false equivalence between incomparable results |
| M389 | Deterministic metadata diff and explicit opt-in proof bundle | Separates digest identity from numeric outcome inference |
| M390 | Bounded CLI verification/compare/proof subprocess witness | Makes reproducible local tools independently usable |
| M391 | Offline bounded aggregate result-file admission | Allows research evidence comparison without server requests |
| M392 | Embedded exact recipe/model/panel/protocol validation | Prevents incompatible result comparisons |
| M393 | Independent reported execution ledger and Mine energy/cost/bridge reconciliation | Rejects corrupted reported arithmetic without claiming a rerun |
| M394 | Same-recipe reported agreement/disagreement and compatible metric deltas | Distinguishes reproducibility from changed assumptions |
| M395 | Accessible local two-file Method UI, clear/stale/error/incompatibility controls | Enables safe local comparison |
| M396 | Deterministic compact export and actual mobile offline tamper/refusal checks | Verifies reproducible portable evidence flows |
| M397 | Packaged read-only `quantai` command and subcommand inventory | Gives researchers a consistent installed entrypoint |
| M398 | Explicit local input paths and no implicit model/trade/network action | Prevents accidental execution |
| M399 | Doctor/version, dependency and evidence/replay inspection safety tests | Makes local runtime and research provenance inspectable |
| M400 | Actual offline wheel console metadata and isolated packaged doctor smoke | Demonstrates installable research toolkit |

## Quantitative and reproducibility evidence

- Offline synthetic attested-panel fixture: four versioned snapshots, two selected at fixed cutoff, one older and one future excluded. Seven expected sessions × two candidate assets =14 expected member-days, six observed/eight missing (seven B, one A), two provider-claim diagnostic returns. Source/manifest and independent exact row replay passed. No bridging missing session, membership rejoin, instrument identity seam, separate capture boundary or declared split/dividend/capital-gain event. Actual legacy Yahoo cache correctly fails admission; no output directory created. A single fixed capture cutoff is retrospective unless applied at each actual decision; no source authenticity or historical publication claim.
- Development artifact fixture: generated 840×8 synthetic panel, registered buy-and-hold/ridge, 6 units, 12 distinct trials/4 aliases/16 lab configs; 12 previous trials plus 12 new =24. Fresh `development-only-*` destination, staged aggregate and five aligned Parquet panels, canonical hash-linked log/alias map, fsync and atomic rename, no overwrite, no holdout/registered artifact. Independent verifier recomputes grid, same chronology, gross/net/cost identity and Sharpe/CAGR/drawdown/CVaR/annual return metrics. Interrupted/resumed and uninterrupted outputs byte-identical. Timestamp null in reconstructed log because checkpoint did not preserve timestamps. During concurrent unrelated source editing the exact source guard correctly refused; final stable-source rerun passed.
- Actual local Coin Metrics BTC series: 5,789 daily rows 2010-07-18 through 2026-05-23, exclude July 2010 14/31 and May 2026 23/31 days; 189 complete months Aug2010–Apr2026, all overlapping daily-derived monthly prices/difficulty/day counts match historic stored monthly parquet except incomplete first month. 165 OOS months Aug2012–Apr2026, expanding fixed naive/drift/price-lag/AR1. MSE .039443/.034735/.035669/.008222; MAE .127681/.159585/.143813/.067810. 12-test Holm rejects AR1-vs-drift on both losses and AR1-vs-price on MAE only (adjusted 1.58e-20, 4.83e-8, 4.92e-8, respectively), not price vs naive or drift. Nested-model and finite-sample limitations; primary H4 not changed. 2020-12-31 and 2026-01-15 cutoffs reproduce 101/161 prefix forecasts exactly. Fixed period slices and alternate 2014 origin inspected, no tuning. Aggregate receipt bc581ab7eab46183026aecf86d6e8abc768ae1fbc2b31d0056c0a2ae9053c939. Daily and monthly source hashes verified unchanged.
- Real full structural graph audit (no training): 203,769 nodes, 234,355 edges, 165 anonymous features, 4,545 illicit/42,019 licit/157,205 unknown. No duplicate/orphan edges; all edges same-step; strict-prior arcs 0 versus snapshot 468,710 directed arcs and all snapshot nodes degree>0. Label coverage pre/post marker 26.396%→22.527%; observed illicit fraction among known 9.156%→2.527%; true prevalence change unidentified range [-.75451,+.75625]. All feature cells finite. Source-designated local group median post JS .008224, max .269778 (f1); neighbor group median .009093, max .755886 (f136), substantial shift pre-marker already (.751675), no onset/causal claim. Synthetic observed positive fraction increases 8.378%→11.392%, 145,206 cross-step edges; median JS .000127/max .000612. Real nodes/edges hashes 6f3b7e90778377457bf747fde3cc776b0973ce4d2b07e22739d20e7121997613 / d500af9139866cbf9756936d7f3334ba172321e558f6df0fcd2b6962f0a89e84 unchanged. No raw rows or identifiers emitted.
- Offline API result documents: exact reviewed recipe/route/operation/status/bytes/pinned synthetic provenance and recomputed economic witness/config digest; strict192 KiB document, receipt/review/semantic recipe/result digests, 200→304 conditional fresh request ID and zero transmitted body but prior represented bytes/digest. Compatible metadata comparisons explicitly do not infer numeric results from differing hashes; opt-in proof bundle includes normalized synthetic recipe settings, not raw result, and is not signed authenticity proof. Actual CLI verify from empty unrelated cwd with PYTHONPATH unset and local TestClient, 43 tests passed.
- Actual packaged CLI wheel built from local exact b1a2d0552dc3e3b544b596b08ac5067361293f6a (ancestor of subsequent extension release): 84 modules, 89 entries, 269,492 bytes, wheel SHA-256 c660e0f9faa1aeb27a0efbb74bd1877c0b6300b8aaf17a981667968b377643c5, exact Git module parity and RECORD checks. `quantai = quantai.cli:main` console entrypoint validated, isolated wheel `doctor` and numeric smoke passed. Existing installed dependencies only, no external install/upload or real market action.
- M280 initial frozen fc5dd11 real registered run exceeded 2,700-second time limit while executing the final EvolveGCN seed; no complete aggregate/H3 verdict emitted. Recoverable registered runner subsequently started on separate exact fc6c9ae source with atomic per-pair checkpoint; first five logistic pair completions verified, next batches continue. Partial results cannot establish H3 and are not publicly published.

- Independent registered checkpoint audit now verifies a single-read canonical envelope digest, exact full grid and registered protocol, independently matched frozen source bytes and original graph-file hashes, per-step/class-support identities and paired H3 arithmetic only on complete grid. On an actual intermediate 16-pair checkpoint, source and input hashes matched, decision_valid=false, h3=null, and no leaderboard/verdict. Four audit regressions pass; no raw graph rows or node identifiers read by this aggregate arithmetic tool. Final H3 cannot be inferred from partial metrics.
- Local result comparison: bounded 4 MiB/100k-node parser with strict keys/shape, embedded recipe/source/version/model/panel/calendar identities, independent reported-order/flat-return/cost/continuity and Mine energy/tariff/bridge/quantile checks. It identifies same-recipe reported metrics agree/disagree versus changed assumptions; cross-family or mismatched panel no deltas, undefined break-even null, separate units, no simulation or authenticity claim. 390px hidden Chrome downloaded four actual product-generated results, imported offline, keyboard compared each family, deterministic compact comparison re-export, tamper/cross-family/stale rejection, no original ledgers/settings/filenames retained in compact result. 51 scoped Python web tests passed, TypeScript and ten production pages built.

- Subsequent independent checkpoint audit at 20/30 completed pairs: source and original input bytes match, checkpoint SHA-256 b6917a00810bcbc35d95454addabf1a13e2d2e55c232d9b834c8b3f2c74180af, canonical payload SHA-256 a09320bcd2f3c9dc9c7c107c9ab14f6c2a3b5342236de0dba73a7c8723a8a9fd. No H3/leaderboard emitted while incomplete. Next GraphSAGE group started.

## Integrated verification

1,081 local tests passed (18 existing dependency/runtime warnings), Ruff, ten Node contracts, TypeScript, 10 static production pages and hidden mobile Chrome passed. The built base-path asset gate and exact unchanged 323-file public-data receipt passed. Clean pinned release smoke covers the packaged command and all documented available CLI entrypoints. Full graph M280 remains checkpointed and pending until the complete 30-pair result is independently reconciled.
