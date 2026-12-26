# Retrospective commodity quote forecasting study (M1185–M1192)

**Research only; no trading signal, recommendation, commercial fitted model,
live market access or as-issued forecast claim.** This pilot uses the exact
World Bank Pink Sheet monthly workbook admitted in M1081–M1088, the 2 December
2026 edition captured 26 December 2026. Its single latest vintage cannot
establish what any historical user actually knew. Original publication,
correction and rights history remain unresolved. No historical registered
QuantAI holdout was reopened and no model weights or raw market rows are exported.

## Frozen design

Design digest computed before the first actual workbook fit:
**ef21ebb2119ef775c7a89dc27b31f8fd567316b8a9140fd1a744d7d2bdfc7095**.
This is a documented frozen local study, not an independently timestamped
public preregistration.

For issue month m, define the issue instant as day 10 at 00:00 UTC and the
regression target as:

~~~text
y(m) = ln(Brent quoted monthly average(m+1) / monthly average(m))
~~~

Both monthly averages are incomplete at issue. This target is **not a tradable
return**, price obtained at issue, or a forecast of an exchange-listed contract.
The latest supported feature month k is either m−1 or m−2 under the native
release proxy. No price from month m or later is used for any feature.
The six fixed predictors are Brent 1-month and 3-month log quote changes
through k; WTI, US natural gas and copper 1-month log quote changes through k;
and the same-unit Brent/WTI log price ratio at k. All lookbacks require every
adjacent monthly quotation. The pinned parser checks series identity/units and
known definition breaks; the frozen feature contract refuses new known-break
specifications rather than silently changing the study. Unrecorded
source-method changes remain possible.

Availability is the second Monday–Friday of the following calendar month,
next UTC midnight, plus declared 0, 3 or 7 calendar days. Three days is the
primary scenario, not selected from holdout performance. Actual holidays,
publication times, and revision vintages are unknown. Exact capture-only time
admits **zero historical issues** in this study.

| Cohort | First issue month | Last issue month | Common observations |
|---|---|---|---:|
| Training | Jan 1985 | Sep 2004 | 237 |
| Tuning | Jan 2005 | Sep 2014 | 117 |
| Holdout | Jan 2015 | Nov 2025 | 131 |

Three intervening issue-month gaps and proxy-label availability checks keep
earlier fitted labels strictly before the first later issue. All 485 planned
observations have the same issue/target support for all three proxies. Any
required missing row causes a fail-closed result. The 803-month source and
485-row study are distinct quantities.

Ridge standardizes features using only its current fitting sample's mean and
population standard deviation (unit scale for degenerate variance). Its
intercept is the fitting sample's response mean and is unpenalized:

~~~text
beta = (X'X + alpha I)^(-1) X'(y - mean(y))
~~~

The objective is summed squared errors plus alpha times squared standardized
slope norm. Choose lowest tuning RMSE within fixed candidates alpha=1,10,100;
tie by smaller alpha. Refit only training+tuning, then evaluate holdout.
This chooses a ridge configuration, not a winner against baselines. Even
if the ridge family loses tuning, its comparison remains visible.
Baselines are zero log change and current fitting-sample mean. No parameters
are updated during holdout. Prediction takes feature-only objects.

## Actual retrospective finding: no credible advantage

All modes choose alpha=100 within the ridge family. Tune ridge RMSE 0.090615
(lag 0/3) and 0.091884 (lag 7) is **worse** than zero 0.082319 and prior-fit
mean 0.082177. The selected alpha is not model approval.

| Lag proxy | Holdout ridge RMSE | Zero RMSE | Mean RMSE | Ridge MAE | Zero MAE | Mean MAE |
|---|---:|---:|---:|---:|---:|---:|
| 0 days | 0.09957124 | 0.09987697 | 0.09986964 | 0.07226582 | 0.07251836 | 0.07223482 |
| **3 days (primary)** | 0.09957124 | 0.09987697 | 0.09986964 | 0.07226582 | 0.07251836 | 0.07223482 |
| 7 days | 0.10029625 | 0.09987697 | 0.09986964 | 0.07206891 | 0.07251836 | 0.07223482 |

Primary ridge improves zero RMSE by only about 0.31% relative while its MAE is
slightly worse than mean. The 7-day delay reverses the RMSE comparison: 74
holdout issues use age one month and 57 age two months, whereas the 0/3-day
delays both use age one month on all 131 issues. The two identical modes are
not independent replications.

The paired statistic is ridge squared error minus zero squared error
averaged on exactly 131 holdout issues. A fixed noncircular moving-block
percentile sensitivity resamples contiguous 12-month issue blocks to 131
observations, 1,000 draws, seed 1729. No p-value, nominal coverage guarantee
or correction for wider model development choices is claimed.

| Lag proxy | Mean squared-loss gap | Descriptive percentile [2.5%,97.5%] | Leave-one-target-year range |
|---|---:|---|---|
| 0/3 days | -0.000060977235 | [-0.000403243404, +0.000225886559] | [-0.000123823326, +0.000026501594] |
| 7 days | +0.000083929900 | [-0.000226840473, +0.000481699020] | [-0.000093746466, +0.000160917189] |

All 1,000 draws completed in each mode. Every interval crosses zero and
leave-year sensitivity can change the sign. These results do **not**
establish reliable superiority. Market execution, transaction costs,
first-release observability and deployment validity are not demonstrated.
The negative/fragile finding is retained.

## Reproduce locally

Use the precise already-admitted CMO-Historical-Data-Monthly.xlsx and
worldbank-commodity-source-receipt.json in an explicit local source
directory. No raw workbook or price records are in the repository.

~~~powershell
python -I -B scripts/audit_commodity_forecast.py --source-dir <explicit-local-pilot-directory>
~~~

Workbook SHA-256: d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14.
Source receipt SHA-256: a5f213e599885f5567950021543b8410fd40ff4b094906f3903e708201082bc3.
Captured at 2026-12-26T04:41:33.854842Z.

Two independent local process replays used NumPy 2.5.5 with numerical
threads capped at one, completed in approximately 0.922/1.031 seconds,
and produced byte-identical 10,432-byte aggregate stdout. File SHA-256:
**e76c8c9a31f3274194c02d0dc3fce7cbe4bb58a0a5f8996642f41e19bba663c8**.
Canonical body SHA-256:
**3dfafb4e640c7f465e2d2111892efd51f92047d85b2c7fedd1c2abaf4a7aeb27**.
Different numerical runtimes/platforms may change low-order arithmetic or
the reported library version; no cross-platform byte-identity claim.

11 focused synthetic tests passed; repository-configured Ruff passed.
Controls cover hand ridge solution, issue/target alignment, unavailable
capture, lag sensitivity, future-label mutation, feature prefix invariance,
fixed support and chronology failure, holdout-label mutation without tuning
change, independent direct block arithmetic, unpinned source denial and
isolated CLI entry.

**Attribution and license scope:** [World Bank, Commodity Price Data (The
Pink Sheet), edition 2 December 2026](https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx).
[Catalog metadata](https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections)
describes CC BY 4.0; [World Bank terms and third-party restrictions](https://datacatalog.worldbank.org/public-licenses)
need independent review. Research fit stays in memory without model weights.
Commercial training/redistribution rights are not cleared.

| Milestone | Deliverable and value |
|---|---|
| M1185 | Source-pinned separate study and pre-fit design digest |
| M1186 | Explicit next-month quoted-change target and lagged-only exact feature support |
| M1187 | Fixed chronological cohorts, proxy-label gates and capture-only zero support |
| M1188 | Training-only standardization, fixed ridge candidates and feature-only prediction |
| M1189 | Pre-holdout tuning, untouched holdout evaluation and paired naive comparisons |
| M1190 | Fixed block and leave-year sensitivity with lag perturbation negative result |
| M1191 | Deterministic aggregate local CLI from the actual admitted workbook |
| M1192 | Hand/synthetic leakage controls, source-gate refusal and reproducible audit evidence |
