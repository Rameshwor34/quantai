# Retrospective ECB reference-FX forecast study (M1225–M1232)

**Research only.** This separate compact study compares predictive arithmetic
on already-admitted latest-vintage ECB reference quotes. It neither obtains
executable FX prices nor provides a trading signal or recommendation. The
model fits remain in local memory, and no actual orders, individual forecasts,
raw source rows or fitted weights are exported. No earlier registered QuantAI
holdout is reopened.

## Frozen design and clock

The design digest was computed before the first actual source load/model fit:
**50b0f179f69cf64d02e2200d5b41da8abc7d7941ac7518859b84a7394b35d059**.
This is a frozen local design, not an independently timestamped public
preregistration.

For each of USD, JPY, GBP and CHF, the quotation Q is explicitly foreign
currency units per one EUR. Every month uses the **same last jointly observed
date** across all four quotes, no more than seven calendar days before
calendar month-end. No distinct per-pair endpoints or quote filling. The
issue instant is the fifth UTC day at 00:00 in month m, predicting

~~~text
y(m,c) = ln(Q(month m+1,c) / Q(month m,c))
~~~

Both endpoint months are incomplete at issue. These log reference-price
changes are not executable portfolio currency returns.

At the issue, the latest completed endpoint month k is either m−1 or m−2
under the already-admitted native ECB clock proxy. The proxy uses
Europe/Berlin midnight of a reference date plus 1, 2 or 7 calendar days.
Two days is the primary lag. Actual historical publication/revision clocks
are not verified; only the latest captured source vintage is available.
Exact capture-only mode supports zero historical issues.

Five features for each currency: own 1- and 3-month log reference-quote
changes through k; arithmetic mean of the other three currencies'
1- and 3-month changes through k; and population standard deviation of the
other three currencies' 1-month changes. All four consecutive joint monthly
endpoints must exist and be available under the stated timing proxy.
No later monthly reference prices or target labels enter features.

| Cohort | First issue | Last issue | Common months |
|---|---|---|---:|
| Train | Jan 2000 | Sep 2009 | 117 |
| Tune | Jan 2010 | Sep 2016 | 81 |
| Holdout | Jan 2017 | Nov 2025 | 107 |

Three intervening issue-month gaps separate the cohorts. Earlier fitted-label
availability must be strictly before first later issue. Label clock is the
maximum of endpoint proxy availability and completion of the target calendar
month. A conservative label-clock metadata correction after the initial
replay enforced calendar month completion even when a final jointly observed
date falls before month-end; exact comparison confirmed unchanged currency
metrics, selected alphas, holdout aggregates, paired statistics, block and
leave-year results. The design digest is unchanged. The source archive has
7,165 rows; the study uses the prescribed 305 issue months and 1,220
currency-month observations per lag, covering 317 distinct monthly endpoints.
Zero planned observations excluded. Used endpoints have maximum three days
to calendar month-end, and none precede the month's final archive date.

Fit separate per-currency ridge models with intercept unpenalized,
fit-only feature means and population standard deviations (unit scale for
zero variance). Select alpha from 1, 10, 100 by per-currency tuning RMSE;
ties choose the smaller value. Refit only train+tune after selecting
ridge configuration, evaluate fixed holdout without updating. Baselines
are zero log change and prior fitting-sample response mean.
Prediction accepts feature-only objects.

## Actual finding: ridge loses the simple baselines

Each currency in every lag selects alpha=100 from the ridge candidates.
Under primary lag 2, all four tuned ridge configurations have higher
tune RMSE than zero. The selection is within the ridge family, not approval
against baselines.

| Lag | Equal-currency holdout ridge RMSE | Zero RMSE | Mean RMSE | Ridge MAE | Zero MAE | Mean MAE |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.01759814 | 0.01743151 | 0.01740743 | 0.01368205 | 0.01363870 | 0.01361564 |
| **2 (primary)** | 0.01759814 | 0.01743151 | 0.01740743 | 0.01368205 | 0.01363870 | 0.01361564 |
| 7 | 0.01758807 | 0.01743151 | 0.01740743 | 0.01379147 | 0.01363870 | 0.01361564 |

The primary ridge aggregate is worse than zero and prior-fit mean on both
metrics. Lag 1 and 2 feature paths coincide, not independent replications.
For lag 7, 16 holdout issues use age-one-month references and 91 use
age-two-month references; aggregate ridge remains worse.

Primary lag-2 per-currency holdout RMSE:

| Quote currency | Ridge | Zero | Prior-fit mean |
|---|---:|---:|---:|
| USD | 0.02057960 | 0.02006298 | 0.02004596 |
| JPY | 0.02090192 | 0.02095455 | 0.02082154 |
| GBP | 0.01425941 | 0.01422479 | 0.01437018 |
| CHF | 0.01323017 | 0.01309463 | 0.01304592 |

JPY's slight primary advantage over zero does not beat the mean baseline.
Under lag 7, CHF ridge RMSE 0.01300419 is below zero 0.01309463 and
mean 0.01304592, but the aggregate fails and the isolated result is not a
prespecified winner or a multiplicity-adjusted claim.

## Preserve monthly cross-currency dependence

All four currencies share EUR as base and common month endpoints.
There are 428 currency-month observations in holdout but only 107
month clusters, not 428 independent observations. For each holdout month,
take the equal-weight four-currency mean of the paired squared-error gap
(ridge minus zero). Reuse the previously verified noncircular moving-block
arithmetic on this 107-month sequence (block 12 months, 1,000 draws,
fixed seed 1729). Report a percentile sensitivity only, not a calibrated
confidence interval or multiple-testing-corrected claim.

| Lag | Mean paired monthly squared-loss gap | Descriptive block percentile range | Leave-one-target-year range |
|---|---:|---|---|
| 1/2 | +0.000005836931 | [+0.000001362150, +0.000014778156] | [+0.000002242076, +0.000009340643] |
| 7 | +0.000005482574 | [-0.000001511328, +0.000013623081] | [+0.000003285087, +0.000008711350] |

All 1,000 draws completed per lag. The primary descriptive block range is
positive (ridge higher loss than zero), and all leave-year gaps are
positive. Lag 7's block range crosses zero, still no evidence of reliable
model improvement. Preserve the negative outcome. Actual forecast
availability, model selection risks, market microstructure, costs and
execution are not established.

## Local reproducibility and source limits

Run with the exact admitted archive and receipt in the source directory
and existing Python/NumPy environment:

~~~powershell
python -I -B scripts/audit_fx_reference_forecast.py --source-dir <explicit-local-pilot-directory>
~~~

Archive eurofxref-hist.zip SHA-256:
94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd.
Receipt ecb-source-receipt.json SHA-256:
9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8.
Internal CSV SHA-256:
c3d85b602f1cea7238dce70095ab5446903dae1373e4eae31959d931fd12b627.
Actual capture UTC 2026-12-26T04:32:51.840630+00:00.

Two final independent process runs (NumPy 2.5.5, numerical threads one)
completed in approximately 1.594/1.656 seconds and produced identical
17,518-byte aggregate outputs. File SHA-256:
**34506ee495ef790185dbe44b0e71f93f94703479a8a2244e8c8a632e46cafd81**.
Canonical body digest:
**c17889e5fb664346be43cbc2fc93123cad03c65aa51b3aef1cf0132dd480f762**.
No cross-platform byte-identity claim. Focused synthetic suite: 11 tests
passed; repository-configured Ruff clean. Tests cover joint endpoint and
missingness, no incomplete trailing month, explicit EUR base, proxy timing,
quote direction, label-month completion, target mutation/prefix invariance,
paired cohort completeness, clock denial, hand ridge, empty/nonfinite
controls, holdout-label mutation leaving tuning unchanged, month-cluster
aggregate arithmetic, source-pin denial and isolated CLI.

Attribution: [European Central Bank euro foreign exchange reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html).
[Admitted historical archive](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip),
[ECB site terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html).
Source identity is verified, not commercial training or redistribution
permission. The archive/model weights remain local and unexported.

| Milestone | Deliverable and value |
|---|---|
| M1225 | Exact source admission, separate frozen design and explicit EUR quote direction |
| M1226 | Last jointly observed monthly endpoints and bounded adjacent source support |
| M1227 | Future target, completed-month label guard, capture-only zero and lag sensitivity |
| M1228 | Fixed chronological cohorts, common currency/month support and feature-only ridge |
| M1229 | Per-currency pre-holdout tune/refit and naive baseline comparison |
| M1230 | Equal currency-month metrics and month-cluster dependence sensitivity |
| M1231 | Actual source-gated repeated aggregate CLI, negative outcome retained |
| M1232 | Hand/hostile/leakage tests, source and receipt digests, reproducibility guide |
