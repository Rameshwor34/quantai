# Q137 — bounded CPU model-cost and matched metric comparison

The audit asks that increased complexity justify its resource use by incremental honest metric gain, with CPU/RTX time and memory measured. This adds a reproducible **fresh single-thread CPU** profile for a fixed earlier-fit reference cohort, not a GPU benchmark, actual trading task, a performance SLA or a new untouched study. The exact B39 prior-only expanding ridge remains unchanged. Its existing source-capture limitations and negative result are preserved.

**Actual laptop/reference-data worker run is still pending.** The owner's computer disconnected after B40. No real source data or private outcomes were moved to the cloud. The two observed profiles below ran on the cloud computer's existing CPU runtime using a wholly generated size-matched fixture, not actual financial source data or the user's machine. They establish a real operational measurement path and fixture-level negative example, not actual laptop capacity or market model benefit. No new paid cloud, GPU, dependencies, training data acquisition or deployment.

## Fixed comparison protocol

- Same five earlier chronological era labels/sizes as B39, with all expanding prior rows and identical held labels between arms. When actual pinned mode is separately run on the authorized existing source directory, first require exact original B39 receipt, exact complete-row counts, same source and clocks, and NumPy ridge MSE/MAE/bias must agree with the existing rational B39 model. It is an exploratory retrospective reference cohort already examined, not prospective evaluation or actual as-issued history.
- Fixed ridge centered fit, original B39 scale 10/10/100bp and penalty 10, unpenalized intercept. Fixed random forest: 64 trees, depth ≤4, minimum leaf size 20, full features, bootstrap, random state 137, one worker. The hypothesis is a nonlinear split might capture conditional threshold effects without high depth; no hyperparameter search or best-era selection. Fit both only on prior eras, never on current held targets; count every held row. Report MSE (bp²), MAE and bias (bp) of reference-index prediction, not financial strategy returns. Foregoing a negative model is a valid research outcome.
- Size-matched generated mode uses generated integer feature values and a stipulated nonlinear response plus noise, exact sizes 450/440/352/181/271, not actual B39 calendar data. It tests resource mechanism and score consistency only. Scope tags cannot pool actual and generated workers.
- Three fresh processes per arm in fixed order ridge/forest/forest/ridge/ridge/forest, same imports/runtime; cap total admitted rows 2,000, exactly four folds, NumPy/BLAS thread limit and RF n_jobs=1. Every child has a 180-second deadline. A failed child blocks the aggregate and reports ordinal/arm; no replacing failed workers or omitting negative outcomes. Measure untraced array preparation, fit and prediction wall/process CPU clocks separately; report sums for four fixed fits/predictions per worker, min/median/max across children. Process startup/source prep/verification and memory tracing are not included in fit/predict sums; lifecycle wall time printed separately.
- Memory is self-process high-water RSS (Linux) or peak working set (Windows). Record before fitting and after the untraced four-fold run; both include interpreter, imports and earlier source preparation. Not per-model isolated memory or a difference of peaks interpreted as allocation. A separate instrumented replay using tracemalloc measures only Python allocations, not all native model buffers; require its model scores equal the untraced run. No timing from the traced run enters untraced totals. Unsupported OS memory is null, not zero. No GPU, VRAM, RTX training, cloud concurrency or sustained capacity inferred.

Design SHA-256 `86dc18c1da89624a063456c0d1b106d12838a0de395dc09226207250a6fc7c55`. Exact stable scores must agree in each arm's three fresh workers; operational observations/hashes are distinct and naturally vary. Input support, runtime, original receipt, scope and design must match. Local test independently checks NumPy ridge prediction against B39's exact rational routine on generated rows. Actual mode additionally fails closed on any original private B39 score disagreement.

## Measured cloud CPU fixture (not laptop)

Python 3.12.16, NumPy 2.3.5, scikit-learn 1.8.0; Linux CPU, single-thread limit. Two six-process profiles, identical stable generated metrics across all twelve workers. Initial run overlapped other local tests; second ran after those tests ended. Retain both as real operational observations rather than cherry-pick the faster result. Shared machine contention, runtime imports and timers can affect tiny ridge measurements.

| Profile / arm | Four-fit wall time min / median / max (ms) | Predict median wall (ms) | Process peak median after fit (MB) | Separate traced Python peak median (kB) |
|---|---:|---:|---:|---:|
| Initial ridge | 0.848 / 1.501 / 3.036 | 0.091 | 157.073 | 191.595 |
| Initial forest | 916.945 / 1420.235 / 1661.115 | 46.504 | 157.401 | 326.062 |
| Repeat ridge | 0.706 / 1.193 / 2.148 | 0.067 | 157.069 | 191.711 |
| Repeat forest | 659.044 / 811.948 / 1111.350 | 38.301 | 157.434 | 322.867 |

Decimal MB/kB convention. Repeat four-fit CPU medians: ridge 1.198 ms and forest 811.878 ms. Process before-fit peak medians about 156.5MB ridge and 156.4MB forest; common runtime stack dominates the measured whole-process high-water mark. No isolated model peak is inferred from subtraction. Initial vs repeat timing differences show why a single tiny fit is not an SLA.

Generated held-row counts 440/352/181/271 (1,244 total). Forest-minus-ridge generated MSE differences in bp² of the artificial response by nominal era: +6.5170, -1.4837, +2.7149, +5.7073. Lower is better. Forest improves only one of four generated slices despite much longer CPU fit time, so retain the negative comparator rather than interpret the known nonlinear fixture as model proof. No actual economic metric gain, actual investment evidence or implication for model efficacy.

Initial canonical operational body `dd3c10bf71003aaf29f838ee1b018e2b18949c43f95a6c1c3f593fb335716e4c`, exact private file pin `5c5e7d5747ceb29ee25f5502babf7ec7f755b9546ce10f06b3ca8b6e68acc1ff`; repeat body `71f3728e845c3c3592f898515689f921eb9a07e81bd1759ff3391d637b3b0b72`, file `de077289929d112862934fee7f9324c1ec1086174c46e69e046bb90dafd845fc`. Receipts differ for observation clocks, but stable metric bodies and matched contrasts agree exactly on the two repeated compatible-runtime profiles.

## Local commands

```text
python -I -B scripts/benchmark_reference_compute_tradeoff.py --generated-size-matched
python -I -B scripts/benchmark_reference_compute_tradeoff.py --source-dir <existing-pinned-private-reference-directory> --write-private-receipt <new-local-private-path>
```

Default output includes scope, held support counts, operational measurements and commitments but omits financial metric values. Opt-in private receipt writes a new file, no overwrite; scores, actual source-derived contrast and worker commitments are for local authorized review only. The operational observations are real timing observations, not byte-identical reproducible timings. Actual mode must run on the authorized local source capture and a compatible installed runtime. No transfer of real data or private score outputs. A genuine economic comparison, real laptop result, RTX/VRAM if separately needed, larger honest cohort, actual prospective results and independent finance validation remain unresolved. Q137 remains a partial evidence gate.

Verification at B40 base `66d6bc857aba93ad56dcb31339a571f636324cf9`: three focused profile tests and 20 total passing including the established native SDK resource suite; Ruff clean. Both generated six-child CLI executions succeeded. One existing AnyIO pytest deprecation warning. Actual laptop mode was not executed because the selected computer was offline; no GPU claim or hosted review CI.
