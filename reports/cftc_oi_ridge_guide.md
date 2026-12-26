# CFTC OI change fixed chronological ridge benchmark (M1593–1600)

A new local AI research baseline using actual official CFTC financial-futures position data already acquired at no cost. It predicts a weekly change in *reported open-interest contract count*, not a price, return, profit, tradable signal, customer benefit, actual order or market opportunity. No extra data downloads, model services, GPUs, fees, credentials or deployment. Source rights remain conditional-review; no distribution of raw records or fitted model artifacts.

## Exact sources and reproduce

Independently re-admit and recompute the already established current capture bridge, pinned SHA-256 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d, and prior historical panel SHA d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087. Both reference exact official [CFTC historical archives](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) 2019–26, [release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm), and no historical release-vintage proof. Use the two exact private source folders detailed in cftc_position_panel_guide and cftc_current_bridge_guide.

```powershell
python scripts/audit_cftc_oi_ridge.py --historical-source-dir "C:\private\cftc-multiyear-private" --current-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\oi-ridge.json"
python scripts/audit_cftc_oi_ridge.py --historical-source-dir "C:\private\cftc-multiyear-private" --current-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\oi-ridge.json" --verify-sha256 <printed-digest>
```

CLI is also stdlib-only with Python -I -S -B. It performs source recomputation, exact source-byte admission and independently reproduces aggregate-only evidence. Fresh file required; no raw predictions, observations, coefficients or model files persisted.

## Fixed model and chronology

Target d is Tuesday at a report-date issue proxy of 00:00 UTC. Target variable = 100*(OI[d]/OI[d-7]-1) in percentage points, rounded to 1e-4 pp ticks. The as-if release clock is report label + 8 calendar days at midnight UTC, strictly before issue. Therefore the latest available prior label is d-14, not d-7. Three exact completed weekly changes end at d-14, d-21, d-28. Need all six exact d,d-7,...,d-35 labels, reconciled category totals and open interest, same code, market-region-commodity identity and literal units. No substituted preceding observation, no holiday or semiweekly bridging. End date Dec 8, 2026, before semiweekly shift. This proxy is retrospective, no claim about actual historical release times, revisions, or issue-vintage admissibility.

Feature vector of three completed weekly OI changes divided by 10 percentage points, plus leveraged-money and asset-manager net shares divided by that historical row's OI. Quantize each dimensionless feature to 1e-4 ticks before fitting. No target/return information enters the features. Fit separate exact-rational linear ridge model per code (EUR FX, Bitcoin, micro Bitcoin, E-mini S&P), using training labels through 2022 only; minimum 40. Fixed lambda=1, intercept unpenalized, objective mean squared error in units of 10 percentage points plus coefficient L2 penalty. Exact Gaussian elimination. No grid search, refit, scaling learnt from holdout, or selection by validation results. The first eligibility pass required identity stability within each six-row chain but did not require the identity to match training metadata. That initial all-four holdout had 138 labels (vs 125 reviewed), with same-cohort zero/ridge MAE EUR 2.5324/2.4697, BTC 5.8098/5.7097, micro BTC 25.7140/24.6398, E-mini 4.2073/4.1834 percentage points; initial receipt SHA d92cd07d4890c3472f2f3a0f63cb521a124cf6e693ee03b11123c3011445c8a5. This is preserved as a diagnostic record, not hidden. The later eligibility change is post-hoc; the reviewed results cannot be considered a pristine holdout. 2023 shown as diagnostic, unused in fitting/tuning. 2024–2026 through Dec 8 frozen-model chronological holdout. No statistical claim of independent registration: code was fixed before the first execution of this experiment, not a timestamped external preregistration, and previous source audits were available. After initial diagnostic, tightened metadata gate to require the exact identity/units observed in training, excluding later unseen stable identity segments as well as transition chains. This was a source-identity correction, disclosed here; lambda, features, lag, target, and training unchanged. The reviewed evaluation is therefore exploratory, not an untouched prospective or registered statistical test. Do not treat it as evidence of forecast skill beyond these exact samples.

Fixed baselines zero change, latest completed weekly change, arithmetic average of three completed changes. Evaluate paired MAE and total absolute-error differences on identical samples within each code; separately show three-core and all-four same-date intersections. Never pool per-contract raw counts or errors across markets. Min 20 evaluation labels, and quarter-deletion paired MAE difference ranges only if all omissions retain at least 20 and ≥2 quarters originally. These ranges are sensitivity diagnostics not confidence intervals or significance tests; serial dependence and source revisions remain.

## Actual reviewed result (not return prediction)

Four models fitted: 197 training targets each EUR FX/BTC/E-mini and 82 micro BTC. The 2023 diagnostic used 46 common targets. Final reviewed holdout 2024–26 has 148 common core targets and 125 all-four targets; micro BTC excluded 21 labels in 2025 and 3 in 2026 for provider identities never present in training, plus chains crossing the transition. This is why exact-unit and metadata gates matter.

MAE on identical all-four final holdout labels, percentage points of OI count change (rounded here for readability; exact integer metrics in receipt):

| Code | Zero | Prior persistence | Rolling mean | Fixed ridge |
|---|---:|---:|---:|---:|
| EUR FX | 2.6012 | 4.1730 | 3.2072 | 2.5292 |
| Bitcoin | 5.8601 | 9.7737 | 6.7253 | 5.7452 |
| Micro BTC | 26.7577 | 40.2386 | 28.4156 | 25.7110 |
| E-mini S&P | 4.0445 | 7.0678 | 5.0069 | 4.0127 |

The ridge's small aggregate error reductions versus zero-change on this specific completed-week target do not establish any price-return skill, investability, or real future performance. The 2025 per-code Bitcoin ridge 4.3871 vs zero 4.2213 is worse; E-mini 4.2404 vs 4.2390 slightly worse (also worse on common labels). For 2026 partial same-common Bitcoin and micro BTC, leave-one-quarter-out paired delta against zero crosses zero, and 2025 all-four quarter deletion range suppressed as too small. These counterexamples are retained, not optimized away. Even ideal OI forecasting would not imply directional returns or any trading edge.

Complete aggregate receipt 28,160 B, exact twice independently and source reverified: SHA-256 3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075; inner digest 1f71e48d1ff22627a7f745fb15d28f5d4b05d6ce650c2cfa331b709f6b4c7b64. No raw-source rows, prediction series or fitted coefficients provided. A prospective institution would require separately acquired as-issued vintages and a new untouched registered experiment for any claim; this is a useful methodological software baseline and limited retrospective diagnostic only. No commercial clearance, live action or valuation.
