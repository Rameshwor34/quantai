# Fixed OI model evidence calibration: exact precision and finite block sensitivity

## Scope and predeclared design

The previous fixed CFTC Treasury slope extension did not improve the original OI ridge convincingly. This independent calibration provides a more precise interpretation of that already-examined data rather than searching for a new predictor. Before numerical replay, the analysis fixed the original and macro models, exact source and cohort gates, 0.01 OI percentage-point descriptive margin (100 ticks), one-tick numerical resolution (0.0001 percentage point), equal-quarter weighting, and all leave-any-two whole-calendar-quarter deletions retaining at least 20 observations. These thresholds are not economically calibrated, confidence intervals, formal equivalence tests or a claim of alpha. No new tuning or data collection, no stochastic resampling, no pooled loss across contract codes.

The actual native baseline receipt and macro extension receipt are first independently reconstructed from original pinned private sources. Their digests must exactly equal 3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075 and b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52. The exact native baseline pin is 3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075. The old native baseline, revised identity guard, matching fixed Treasury feature and same training (2019–22), untuned validation 2023, and later 2024–26 already-examined sample are retained. Actual CFTC bridge SHA 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d, Treasury archive source receipt 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3, current Treasury XML source receipt e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d. Source terms remain conditional local research. [CFTC historical data](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), [Treasury archive](https://home.treasury.gov/interest-rates-data-csv-archive/) and [Treasury XML documentation](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) describe underlying sources.

## Quantization and support

One target tick = 0.0001 OI percentage point. Quantized target y and model forecasts p are rounded integers in original models. Report exact paired mean D = sum(|y - p_macro| - |y - p_baseline|)/n as rational numerator/denominator. Subtracting separately rounded displayed MAEs can differ from D by up to one tick, so both values and the discrepancy are explicitly preserved. All actual prior published integer error totals and displayed MAEs (macro, baseline, zero) and revised native/added-feature support are checked against recomputed receipts.

To separate quantization from model choice, keep the same exact rational fitted coefficients, use the original unrounded OI percentage change from exact integer report counts and unrounded fitted prediction from fixed feature vectors. There is NO refit to unrounded training or new features; the arithmetic comparison measures only terminal target/prediction rounding. Each rounded target or prediction is within half a tick of the unrounded value. Each absolute error can change by at most one tick, so paired absolute-error delta can change by at most two ticks under this comparison. Preserve rigorous outward integer milli-tick intervals for unrounded means, their difference from rounded means and max per-row quantization effect. No raw predictions, targets or coefficient vectors are exported. This cannot measure unknown provider reporting/revision effects.

Original unrestricted eligible support, previously revised training identity guard and current matched slope support are separately counted. On combined 2024–26 retrospective cohort, original four-code common support was 138; revised identity guard 125; Treasury slope support 125. Three-core common counts are 148 throughout. The underlying revision removed 13 four-code dates, not a macro-feature availability failure. This is a previously observed posthoc eligibility change, not pristine validation. Micro Bitcoin contract has sparse early training/identity coverage, and comparisons on common and per-code cohorts overlap.

## Finite block sensitivity

The original event-weighted mean, equal calendar-quarter-weight mean, and every possible two-distinct-quarter deletion leaving at least 20 observations are computed using exact rational arithmetic. Each remaining per-event loss is already fixed; no refitting or selection within block. Keep minimum and maximum of tested deletion means, number of valid and insufficient deletions, and worst absolute value across tested original/alternative means. If no deletion is eligible, report absence; do not imply robustness to unavailable blocks. Add two ticks to that worst absolute rounded-support bound as the conservative generic unrounded bound. This applies only to the tested set of deterministic supports, not unexamined future distributions or statistical confidence. Serial dependence, shared dates and overlapping year/common/cohort cells preclude counting these as independent inference tests. No inference p-values or trading results are reported.

## Actual findings

Across 55 overlapping predeclared contract/cohort/window comparison cells, all tested finite-support bounds are below 100 ticks even under the generic +2 tick quantization bound. The worst conservative bound is exactly 1087/13 ticks (~83.615 ticks = 0.00836 OI percentage point), in the 2023 untuned micro Bitcoin code 133742 per-contract and four-common cells. Only 36 cells are within one tick on tested rounded-support means. Five cells have no valid two-quarter deletion retaining 20 targets: all 2025 four-common cells at n=31 and micro Bitcoin per-contract at n=31. The absence of larger effects here is a descriptive finite-sample result under a declared threshold, not evidence of practical equivalence for any future model. The threshold is descriptive, not an economically calibrated recommendation.

| Combined 2024–26 already examined per-contract | n | Exact rounded-error mean macro minus no macro (ticks) | Same fitted models unrounded mean bounds (milli-ticks) | Two-quarter deletion mean min/max (ticks) |
|---|---:|---:|---:|---:|
| 099741 | 148 | -7/148 | [-58,-57] | [-15/122,8/123] |
| 133741 | 148 | 23/148 | [111,112] | [0,3/11] |
| 133742 | 125 | 1299/125 | [10464,10465] | [-202/107,223/14] |
| 13874A | 148 | 21/74 | [282,283] | [7/61,24/61] |

The signs of combined mean changes persist in unrounded predictions, but first, second and fourth effects are smaller than one tick, and micro Bitcoin reverses under some block deletions. For 099741 the previously displayed rounded MAE differed by one tick, despite exact mean reduction being less than 0.05 tick. Its raw-precision result remains a tiny negative effect (~0.0575 tick). Three of four combined mean macro effects are positive (worse), and none justifies promotion. The actual fixed model feature variation is a negligible descriptive effect under the predeclared margin without evidence of forecasting or trading value. No causal claims; no historical first-release, genuine prospective skill, statistically significant/equivalent or return claims.

## Reproduction

Existing full QuantAI environment, including native source parsers and M1736/M1848 modules, required; no new dependencies. Explicit private paths only, no network; output destination parent must exist and output cannot overwrite a file.

    python -I -B scripts/audit_macro_evidence_calibration.py --historical-source-dir "C:\private\cftc-multiyear-private" --cftc-source-dir "C:\private\cftc-current-private" --archival-source-dir "C:\private\treasury-archive" --treasury-source-dir "C:\private\treasury-current-private" --receipt "C:\private-output\macro-calibration.json"

Repeat with a distinct output path or add --verify-sha256 plus the exact independently trusted receipt SHA. Two final actual aggregate outputs matched 75916 B SHA-256 dda455608fbebe290a3239ec4e596bf60ddb8e7f6f33754bc0e320f845a25c2f, inner canonical SHA-256 1f8a4af9e7386f31ec194c527ed03c05deb169b5b664e0b39cd13f504bb13181. Explicit source recomposition verified, 17 focused tests and repository-config Ruff passed. No raw reports, fitted models, actual target/prediction rows, orders or paid data use.

## Eight criteria

1. M1929: Freeze effect/margin and deterministic block rules before this numeric calibration; explicitly previously examined cohort.
2. M1930: Independently rederive original revised baseline and macro exact source receipt pins, fail if changed.
3. M1931: Reconstruct native original broader eligibility, prior identity-revised support and macro-supported matched sample; verify prior native support.
4. M1932: Reconcile actual per-code and common paired total error and separately rounded MAEs with former receipts, preserve exact mean and display discrepancy.
5. M1933: Fixed-model exact raw target/prediction arithmetic and outward milli-tick bounds, no refitting, prove two-tick generic paired rounding bound.
6. M1934: Equal-quarter weighting, all eligible two-quarter removals, insufficient support accounting and conservative finite support bound.
7. M1935: Actual negligible/negative effect with overlapping cohort limitations, descriptive margin and no statistical equivalence claim.
8. M1936: Aggregate-only deterministic actual replays, independent verification, strict no-overwrite CLI and regression tests.
