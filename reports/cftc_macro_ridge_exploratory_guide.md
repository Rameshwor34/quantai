# Fixed exploratory Treasury slope extension to the CFTC OI ridge baseline

## Decision made before this extension's numerical run

Add exactly one feature, US Treasury nominal 10-year minus 2-year annual par yield slope, in units of ten annual percentage points. No interest-rate levels, alternative tenors, macro data series, extra lags or optimizer settings were selected after this extension's outcomes. This design was specified before its first numerical execution; it is not historical preregistration. The earlier CFTC 2019–26 ridge study already examined these years and revised identity eligibility after the initial diagnostic. This extension intentionally preserves that revised guard and tests only incremental descriptive predictive error, not a pristine holdout or live trading model.

Retain original CFTC Tuesday target d−7 to d open-interest percent change, same contract and unit, exact six Tuesday chain d through d−35, reconciled rows; fixed 8-day retrospective availability delay, latest predictor report date d−14 strictly earlier than issue d at 00:00 UTC. No price data, return, signal generation or coefficients are exported. Original five features, target quantization and fixed exact rational ridge lambda=1 with unpenalized intercept remain unchanged. The sixth feature is:

    treasury_slope_ticks = round((nominal_10yr_percent - nominal_2yr_percent) * 10000 / 10)

The annual yield quote is different from realized holding-period return. The Treasury prior-date proxy is fixed: nominal label plus two local New York calendar days at local midnight, converted to UTC, strictly earlier than issue; maximum age ten local days. Select the latest eligible nominal date, reject absent or stale tenor, do not fall back to an older complete row. No actual historical release timestamps, source vintages or simultaneous availability established. Current annual data captured December 26, 2026, after all examined weekly issues.

Training 2019–2022 only; 2023 untouched by tuning; evaluation 2024–2026 (partial last weekly label 2026-12-08) already examined in earlier study. Freeze both models before evaluating validation and later labels, both fit on exactly same per-code Treasury-supported training observations. Native no-macro model uses original implementation; new model uses same exact rational objective and appends only the fixed slope. A zero or constant macro feature test proves exact equivalence to the no-macro fit, including intercept treatment. Min train 40 and min evaluation 20, no cross-contract pooled error. Comparators zero change, latest available weekly persistence, three-week rolling mean, native no-macro ridge, new macro ridge. All comparisons use precisely the same per-contract or four-code/three-core common evaluation labels. Paired loss is OI percentage-point MAE, original target units of 10,000 ticks per percentage point; total paired absolute-error tick differences retained to avoid rounded-MAE ambiguity. Quarter-out mean delta ranges are descriptive sensitivity, not confidence intervals or statistical significance. No tuning, no claimed alpha.

## Actual source lineage

- Official [CFTC historical compressed data](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) and pinned TFF historical/current archive bridge SHA 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d. Existing native 2019–24 and 2025–26 source loaders and exact original contract identity/units eligibility are reused. Revised original study already ruled out later unseen training contract identity; no change in that guard.
- Official [Treasury archive](https://home.treasury.gov/interest-rates-data-csv-archive/) source receipt SHA 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3 and [current XML source](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) M1736 receipt SHA e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d; exact native source admissions and current quote mapping retained. No older/newer date overlap, no revision agreement established.
- Conditional rights review remains; no raw data redistribution, paid service or commercial clearance, no new acquisition. Aggregate receipt exports no raw rows, feature vectors, fitted coefficients or per-target predictions.

## Actual support and results

All eligible original revised CFTC observations acquired the fixed Treasury feature: no additional supported-week attrition caused by Treasury. Common-support counts exactly match prior revised baseline, enabling direct paired comparison on the same training and evaluation cohorts. Training counts in code order 099741, 133741, 133742, 13874A are 197, 197, 82 and 197; micro Bitcoin contract 133742 has no eligible labels for 2019 or 2020, and 30 in 2021, 52 in 2022. In 2025, 21 of its labels fail the existing unseen trained identity criterion; in 2026 another 3 fail and 5 fail noncomparable week-chain tests. This is not treated as a new Treasury restriction.

| Window | Four-contract common targets | Three-core common targets |
|---|---:|---:|
| 2023 untuned validation | 46 | 46 |
| 2024 | 53 | 53 |
| 2025 | 31 | 46 |
| 2026 partial | 41 | 49 |
| 2024–26 already examined | 125 | 148 |

Per-contract combined 2024–26 retrospective evaluation (MAE ticks, divide by 10000 to express annual-agnostic OI change percentage-point error):

| CFTC code | Targets | Zero | Persistence | Rolling mean | No macro ridge | Macro ridge | Total paired macro−no macro absolute error ticks | Leave-one-quarter-out macro−no macro mean delta (rounded ticks) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 099741 | 148 | 24682 | 40160 | 30865 | 24063 | 24062 | -7 | 0…0 |
| 133741 | 148 | 56213 | 94868 | 64683 | 55604 | 55604 | +23 | 0…0 |
| 133742 | 125 | 267577 | 402386 | 284156 | 257110 | 257120 | +1299 | 0…13 |
| 13874A | 148 | 40328 | 71302 | 49786 | 40039 | 40040 | +42 | 0…0 |

On the same four-contract common cohort (125 targets), macro-minus-no-macro total paired error ticks are -6, +26, +1299, +48 in code order. The small negative total on 099741 is a marginal reduction (less than 0.05 target ticks per observation despite MAE rounding). The other three worsen; micro 133742 worsens about 10.4 ticks per observation, approximately 0.00104 OI percentage points, not a meaningful gain. The fixed slope extension offers **no convincing incremental benefit** over the original model and the original ridge itself is not consistently superior to zero across annual subperiods. In 2025, codes 133741 and 13874A have macro MAE 43871 and 42404 vs zero 42213 and 42390 respectively. No attempt made to rescue the outcome by tuning, adding more macro features or choosing a favorable year. Both models compare favorably to persistence in these retrospective aggregate cohorts, but this offers no evidence of investment return or live alpha. No inferred causal mechanism from Treasury to open interest. The correct engineering decision is not to promote this extension as an improvement.

## Reproduce

Use existing QuantAI Python environment (existing package imports and timezone data, no new dependencies) and M1736 native Treasury bridge. All sources local, explicitly supplied; output parent must exist, no overwrite.

    python -I -B scripts/audit_cftc_macro_ridge_exploratory.py --historical-source-dir "C:\private\cftc-multiyear-private" --cftc-source-dir "C:\private\cftc-current-private" --archival-source-dir "C:\private\treasury-archive" --treasury-source-dir "C:\private\treasury-current-private" --receipt "C:\private-output\macro-ridge.json"

Generate twice with separate filenames or add --verify-sha256 and independently trusted hash to recompose and compare an existing output. Actual aggregate outputs both 33531 bytes SHA-256 b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52, inner canonical SHA-256 84ebdf31c835da98ad8bd75343a572b4d38c4e3073cccb3b040a41f10034fd26. Explicit source recomposition verification succeeded. Eighteen focused tests and repository-config Ruff passed.

## Eight engineering criteria

1. M1841: Fixed incremental design (single slope, fixed proxy, lag/lambda/identity guard) specified before the extension run, and previously examined dates explicitly classified.
2. M1842: Native source-pinned CFTC and archival/current Treasury bridge, no data downloads or new raw outputs.
3. M1843: Strict prior New York local calendar clock, DST and age, latest complete-tenor gate without fallback, explicit quote units.
4. M1844: Same exact matched training support; original native ridge and appended feature ridge fixed rational solution, invariant tests.
5. M1845: Same per-contract and common evaluation cohorts, minimum support, no macro-data-driven eligibility tuning.
6. M1846: Exact paired OI MAE, baseline comparisons and quarter-out sensitivity, no price or performance claims.
7. M1847: Actual negative/negligible incremental result and micro-Bitcoin sparse/identity-change diagnostics; explicitly no promotion as improved model.
8. M1848: Deterministic aggregate-only offline no-overwrite receipt, repeated actual runs and regression tests.

No fees, financial securities orders, deployment, active checkout writes or raw-data redistribution occurred.
