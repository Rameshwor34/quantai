# QuantAI seventh extension: M241–M280

**Date:** 25 December 2026. Starting revision: fc5dd11. Continues [M201–M240](extension_240_milestones.md).
Scope: controlled data reconstruction, causal evaluation, known-ground-truth synthetic checks, bounded research and local installability. No operational trading/mining/financial advice or external package publication. No claim of prospective real-world validation.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M241 | Strict offline equity cache gate and isolated output | Prevents hidden vendor-download and mutable-input fallback |
| M242 | Explicit membership cutoff and covering-cache trim | Prevents expanding the period beyond evidence |
| M243 | Cache preflight, source hashes and unavailable-bar witnesses | Makes incomplete historical input visible |
| M244 | Full-candidate coverage separate from priced subset; vendor witness | Quantifies selection and missingness |
| M245 | Audited source/output/manifest/row lineage and unit checks | Enables reproducible data admission |
| M246 | Full isolated existing-cache rebuild and old same-window comparison | Tests actual data pipeline without rewriting empirical evidence |
| M247 | Known null and planted-signal synthetic DGP across fixed seeds | Tests evaluation against known ground truth |
| M248 | Purged development folds and independent decision-clock holdout | Prevents label-boundary leakage |
| M249 | Deliberately invalid future-label canary with explicit label | Detects spuriously perfect prediction |
| M250 | Repeated-seed honest baseline, coefficient and skill comparison | Checks ability to recover planted signal versus null |
| M251 | Fixed next-bar cost grid and cost monotonic/identity checks | Separates signal skill from trading-friction assumptions |
| M252 | Deterministic aggregate econometric-control CLI | Enables replication |
| M253 | Align past-only allocation decisions with execution clock | Connects portfolio methods to realistic hypothetical order chronology |
| M254 | Cash-funded partial fills and explicit hypothetical liquidity/cost | Prevents frictionless execution assumptions |
| M255 | Exact market P&L/friction/terminal NAV bridge | Independently reconciles actual and ideal model differences |
| M256 | Constraint witnesses, target distance, concentration and stress | Explains allocation deviation |
| M257 | Predeclared 36-scenario policy, participation and friction matrix | Avoids post-test scenario selection |
| M258 | Deterministic aggregate allocation/execution CLI | Enables inspectable strategy comparison |
| M259 | Toy graph stable, weak and inverted causal signal | Tests drift under known truth |
| M260 | Explicit MCAR, label- and score-dependent observation models | Tests missing-label bias |
| M261 | Chronological fitting, calibration and policy decisions | Prevents test-label tuning |
| M262 | Verify latent truth is contained in descriptive unknown-label bounds | Independently tests uncertainty formulas |
| M263 | Future topology leakage canary and rank/threshold miss attribution | Distinguishes causal feature and policy failures |
| M264 | Fixed-factorial seed sensitivity with aggregate-only CLI | Makes controlled results reproducible |
| M265 | Deterministic OpenAPI inventory and legacy alias validation | Makes contract compatibility verifiable |
| M266 | Canonical sorted OpenAPI bytes and version digest | Anchors stable API schema identity |
| M267 | Snapshot representation hash, exact ETag and 304 parity | Anchors public aggregate representation identity |
| M268 | Server-generated correlation and version/error metadata | Improves diagnostics without accepting user trace IDs |
| M269 | Fixed-cardinality aggregate no-store process counters and histograms | Enables bounded local observability |
| M270 | Separate liveness/readiness and controlled response-size/latency/concurrency checks | Tests resource behavior without live service disruption |
| M271 | Update pinned audit to include actual synthetic crypto M240 | Keeps corrected evidence distinct and current |
| M272 | Combined replay comparison, immutable 240 register and receipts | Enables inspection of actual outcomes |
| M273 | Lazy 100-row accessible paginated evidence tables | Reduces unnecessary dormant rendering |
| M274 | Native numeric chart fallback and guarded renderer failure | Preserves evidence access even if Canvas fails |
| M275 | Mobile keyboard navigation, focus restoration and scrollable tables | Makes research tools easier to navigate |
| M276 | Fail-closed malformed catalog/data, safe error route and retry browser checks | Prevents unreliable results becoming evidence |
| M277 | Build a local offline wheel from exact pinned source archive | Demonstrates build/installability without cloud services |
| M278 | Verify package RECORD hashes, path/scope and dependency metadata | Detects packaging tamper or raw dataset/model leakage |
| M279 | Isolated wheel import and numerical/research-profile smoke | Tests actual packaged library rather than working-tree imports |
| M280 | Full corrected real Elliptic registered graph replay | Reconciled all 30 model-seed pairs; corrected post-drift H3 inference |

## Actual controlled and data-reconstruction evidence

- Full strict local offline equity rebuild in 87.81 seconds using 737 existing Yahoo cache symbols and available Kaggle archive; 1,728,300 rows, 720/773 priced candidates (633 Yahoo, 87 Kaggle, 53 missing), 729 priced membership intervals, 2 identity seams, nine vendor-conflict assumptions vs 11 historical. 1,396 source fingerprints and output manifest/lineage checks passed. Prior original 1,728,933 rows narrowed to Dec21 yield exactly 1,728,300 rows, but fewer conflict assumptions means counts do not establish result equality. 1,687,418 legacy Yahoo rows have unverified adjusted-price basis; 115 symbols without complete bars do not prove delisting. 434 informative vendor comparisons, median rounded Spearman 1.0; worst year 2018 109,127/126,751 member-days (17,624 missing); 2026 truncated 120,888/122,737 (1,849 missing). Requested end Dec21 2026 matches latest effective snapshot. Original raw files and historical reported investment results untouched.
- Econometric control: eight fixed seeds per null/planted DGP, 512 bars; AR(1) predictor phi=.7, next-return coefficient null 0 or planted .012, uniform independent noise. Honest null mean MSE skill .2143%, direction 50.98%, 1/8 exceeded descriptive 1% threshold; planted honest mean MSE skill 7.3774%, direction 57.87%, fitted coefficient .0126654. Deliberate future-label canary near-zero MSE and 100% direction, always invalid/nontradable. 32 run records, 96 cost scenarios 0/5/25 bps, exact cost monotonicity. Receipt SHA-256 1932d6d3e7702856429b83809c57da54eccb727edce48bf1e1a52005591ca8fc. Not a calibrated statistical false-positive rate or real performance.
- Allocator/execution study: fixed equal/inverse-vol/HRP, 2/10/25% hypothetical participation and 10% double friction, three pinned synthetic panels, last 240 rows (120 warmup/120 held-out, four orders), 36 scenarios, 385 requested orders exceed caps. Max terminal NAV bridge error 6.685e-10 USD. At base 10%, crypto HRP actual hypothetical $661,953 vs different ideal frictionless reference $608,053, cost $2,498; post-fill target distance .03823. Exposure/path effects can dominate cost; no claims of anticipated returns or real market capacity. Aggregate receipt 891d497c4b85de05b400f82e0a43a1e8e4201b444a332ac606f7160cc4b7affa.
- Controlled toy AML: 27 trials (3 seeds×3 signal regimes×3 label masks), 2,940 toy nodes each. 2,592 defined latent precision/recall checks, zero violations. MCAR post ranking recall stable .57031 / weak .30365 / inverted 0; label-dependent .56739/.30148/0; score-dependent .56739/.30657/0. Known-minus-latent stable recall bias -.10232 under label-dependent vs +.04480 under score-dependent mask. Seed0 stable 114 latent positives, ranking miss47 and extra gate miss1; inverted rank miss114/gate miss0. Two future edges change naive degree but not causal earlier features. This tests a generated graph, not real subject behavior or H3.
- Local package built from exact fc5dd11f95d67f8464f123e98f2dda0d04ae0962. Git source archive SHA-256 09971ae63451fc26e33149a1a10723fa8fb5806b0daa2105d42ff588ad45710c; dependency lock SHA-256 ece41bf5f1e122ee84863b4852188b19dd7997ea7d5499388ecfbf380ca05d4e; wheel quantai-0.1.0-py3-none-any.whl, 205,939 bytes, 68 Python modules /72 entries, SHA-256 acfe05afb5c14afa1a4c0383727939155e641c4f15a5598d743169ac43c2cc2d. RECORD and dependencies verified, isolated Python numerical/import smoke passed against the actual wheel. Existing installed dependencies used; not a clean cold dependency installation. No index contacted, no upload. Root license absent, package MIT metadata is not independent commercial or legal clearance.
- M280 full registered six-model, five-seed real Elliptic replay is frozen at fc5dd11, aggregate-only with no raw rows exported; new independent audit reconciles known-class support, harmonic F1, leaderboard and H3 t-interval using saved per-seed metrics. Historical real aggregate arithmetic passes (16,670 known test, 1,083 illicit; post 6,687 known/169 illicit), but historical models are not represented as corrected. Per-step seed rows are not persisted, so aggregate curve range/shape is checked, not recomputed. Full current replay result pending.

- API full 203 tests passed (19 new). 30 canonical operations and 60 total aliases, unique IDs and local schema refs, canonical byte digest and ETag/304 parity, server UUID correlation, fixed-cardinality privacy-safe counters and no-store metrics, explicit live/readiness distinction. Five local bounded GETs returned 65,696 bytes total with 5 completed/0 incomplete; one-host timing is not a production SLA or load test.

- Web mobile 390px browser: Risk 31,444→512 DOM elements (~98.4% reduction), dormant table rows 2,976→0; Backtest 4,072→1,032, dormant rows 710→8 (legacy ladder details). All six routes fit the tested viewport, one H1 and zero unlabeled visible native form controls. Actual Canvas failure fallback, native keyboard and navigation focus, malformed-catalog rejection then valid retry, exact M120/M240 audit table, all 22 pinned file URLs and 240 register rows verified. No public data regenerated.

## Integrated verification

848 local tests passed (8 dependency/runtime warnings); Ruff, seven Node contracts, TypeScript, 10 static pages, hidden mobile Chrome and unchanged built 323-file public receipt/base-path checks passed. M280 remains the one pending full experiment; no real graph claim before the final receipt and arithmetic audit. The clean Git release preflight is mandatory before push.

## M280 recovery update

The initial full registered real Elliptic replay on fc5dd11f95d67f8464f123e98f2dda0d04ae0962 timed out at 2,700.031 seconds while executing final EvolveGCN seed 4. Failed receipt SHA-256 7e308d0e5fde8315da2ee4a9b44a73645bf4af489db8db9053e8db967c10ed59. Only the plan and log were emitted; no complete benchmark aggregate, and no H3 result is inferred. See [M339–M344](extension_360_milestones.md) for the exact aggregate recovery runner subsequently added. Full registered recovery is restarted on frozen fc6c9ae7f56e6997e812358a7307bef104fe29dd. Completed checkpoints retain aggregate per-model/seed/per-step metrics. They have no H3 verdict until all 30 eligible work units finish and independently reconcile. The initial 15 logistic/tree pairs have been preserved, and the next GCN group is running. M280 remains pending.

## M280 completed: independently reconciled registered real replay

The frozen recovery on `fc6c9ae7f56e6997e812358a7307bef104fe29dd` completed all 30 planned model-seed combinations, six models and five seeds, fixed threshold .5, train steps 1-34 and test steps 35-49 with drift at 43. The runner returned `complete=true` and `decision_valid=true`; independent source, input byte, model/seed support, probability calibration bin accounting and exact consolidated result checks all passed. Known test support 16,670 (1,083 illicit), pre-drift 9,983 (914 illicit), post-drift 6,687 (169 illicit). Full graph 203,769 nodes, 234,355 edges, 165 supplied features; 157,205 unknown labels (77.15%). Causal edge handling and degrees do not independently establish temporal provenance of anonymous supplied features.

| Registered window | Historical mean GNN - tree F1 | Corrected mean | Corrected 95% paired-seed t interval | Corrected H3 decision |
|---|---:|---:|---:|---|
| Pooled 35-49 | -0.308565 | -0.299000 | [-0.318116, -0.279884] | Not rejected |
| Post-drift 43-49 | +0.006205 | +0.000080 | [-0.006939, +0.007099] | Not rejected |

The corrected post-drift result no longer supports rejecting H3. A failure to reject is not equivalence. LightGBM still ranks first pooled F1 .772699; random forest .770985; GraphSAGE .613447; GCN .569649; logistic .306677; EvolveGCN .235430. Post-drift F1 is very low (logistic .105360; best GNN EvolveGCN .048453). Seed-paired intervals are conditional model-training variability, not independent time-period or population uncertainty. No operational AML inference or prospective holdout claim.

Post-hoc influence: leaving out GCN shifts post-drift gap to +.009474, leaving out EvolveGCN shifts it to -.010275; the registered family is unchanged. Post-drift macro-step gap .013051, known-count-weighted .005056 and positive-weighted .025669 are distinct from pooled F1. Removing contiguous steps 47-48 or 48-49 changes unweighted macro gap sign. Historical comparison matches graph, seeds, threshold and pooled/post support; changes cannot be attributed to a single correction. Do not select a post-hoc family as an alternative registered conclusion.

Aggregate-only exact file SHA-256: checkpoint `10a72ecf10dc5100309c0c2fc6a01d9ff396eba7066a03e8dbbd5e32d989e59a`; final runner report `4fc5f715a2cd408e4bc33b7d0b4ca1760431fde23894aeb152660c439912e80d`; independent aggregate audit `8cd88ec8cda82ad47ecf10a505fa1d4661a4375a1f06dd7929526a3a12f1139c`; complete-family audit `04a92550f90df11fd13ca7445b97ffd2561177606aebb25d6f44f4bdd220686b`. Full checkpoint and raw data remain local, never published. The prior 323-file public snapshot remains historical and byte-identical; this report is the corrected aggregate result.
## Public aggregate arithmetic witness

[Minimal aggregate-only JSON](registered_graph_replay_summary.json) now exposes the 30 complete model-seed F1 pairs, known-class supports, protocol and frozen-source hashes for independent H3 arithmetic. File SHA-256 f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460; canonical content 15933533368006b75e942640b4d66b03d7615baa933ee07691ce6c94db256fb0. This witness is not raw-score verification or a new experiment; historical public data stay unchanged. Run python scripts/verify_registered_graph_summary.py verify --summary reports/registered_graph_replay_summary.json --expected-sha256 f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460. The exact aggregate is also included in the optional documentation evidence bundle.
