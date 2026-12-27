# Q180 — paired dated financial metric uncertainty scenarios

The 320-item audit specifically asks for intervals with stated estimands and dates. Existing Sharpe block bootstrap utilities, precision design, horizon-tail study and exact path-order diagnostics remain intact. This new local profile gives **pointwise resampling scenario intervals**, not independently calibrated confidence levels, a significance test, or a prediction interval. No market data, real model training, actual holdout opening, financial advice or trade. One fixed paired reported-net return series and benchmark on the identical admitted date sequence.

## Data/cutoff and estimands

Use the existing bounded [neutral paired-return local intake](../src/quantai/research/external_strategy_validation.py) CSV schema, `date,strategy_return,benchmark_return`, and two separate independently recorded SHA-256 pins for source and evaluation plan. Returns are supplied simple net fractions with positive wealth; no inferred fees, funding, cash flows or adjusted returns; no recomputation of strategy exposures. Optional source turnover is structurally validated by the native parser, not used for an additional charge. The plan is exact JSON:

- schema `quantai-paired-metric-intervals-v1`, scope `generated_only` or `private_authorized_research`;
- return_basis `both_reported_net_no_additional_cost`, clock `calendar_daily` or `business_daily`;
- expected_dates: 168–4,096 explicit strictly increasing ISO dates from a separately fixed calendar/period declaration; source dates must match this entire list byte-parsed to date values. Calendar-daily dates must be contiguous; business-daily dates are weekday-only and caller-declared holiday/gap handling is unauthenticated. Do not simply derive the expected list from available returns in a real study.
- calendar_basis `independently_pinned_caller_declared_expected_dates_unverified`, evaluation_status `descriptive_fixed_cohort_not_registered_holdout`. This is a declaration, not confirmation of source licensing, missing dates, historical availability, correct valuation/costs, nonoverlap, prior selection or predictive validity. Actual evidence requires separate authorization and review. Do not reopen the project's historical holdout.

For each strategy and benchmark, compute the existing native point formulas and paired comparison:

| Estimand | Definition and unit |
|---|---|
| Annual arithmetic mean | Per-session mean simple return × 252 or 365 according to declared clock; fraction/year, not compound realized annual return. |
| Annualized sample SD | Sample SD (n-1) × sqrt(cadence); conventional scaling, not a long-run variance estimate. |
| Annualized zero-risk-free Sharpe | Mean/simple-return sample SD × sqrt(cadence); zero assumed risk-free, undefined near zero variance. Not an excess benchmark Sharpe or autocorrelation-adjusted Sharpe. |
| Cohort compound return | Product(1+r)-1 over identical fixed length, unit initial NAV; log-safe arithmetic. |
| Cohort maximum drawdown depth | Max closing peak-to-trough loss fraction including initial unit NAV; positive depth, path-dependent. |
| Signed one-session empirical VaR/ES 95% | Negative-return losses; nearest-rank 95% quantile and upper fractional 5% tail mean, may be negative, no distributional extrapolation. |
| Strategy-minus-benchmark | Difference of corresponding metrics calculated **inside each matched draw**, not subtraction of marginal interval endpoints. Positive drawdown or ES difference means worse loss, unlike positive mean return difference. |
| Active mean, tracking error and information ratio | From per-session strategy-minus-benchmark return differences, annual arithmetic mean, sample SD × sqrt(cadence), and scaled mean/SD. Active difference is not a compounded investable NAV. |

Every report records cohort first/last dates, count, basis, annualization, method, input pins and explicit scope. Native point formulas are independently compared with vectorized batch arithmetic and a direct NAV/drawdown oracle.

## Fixed dependence and support protocol

Use 999 generated paths of the original cohort length per block length 1, 5, 21 and 63 observations. Non-circular moving blocks draw uniformly from valid within-cohort consecutive start positions, then concatenate and truncate only the last block. No end-to-start wrap within a block, but block joins are artificial and can change path statistics. The very same index matrix applies to both arms, all metrics and active differences. Base seed 4817 + length; use bounded 32-draw batches. The length-one case is a dependence-ignoring reference, not the preferred estimator. All supported lengths are displayed; no selecting the shortest range or a favorable result. A block length is withheld if the cohort has fewer than eight full nonoverlapping blocks; this is a nominal support rule, not an effective independent sample count.

Report linear 2.5th/97.5th percentiles of each metric's 999 draws individually. This is a **pointwise 95% conditional resampling scenario range**, not a simultaneous interval, a confidence claim, a bootstrap p-value, evidence of causal alpha or guaranteed future coverage. Dependent block bootstrap validity for inference requires additional regularity and calibration, and nonstationarity/heavy tails can invalidate that interpretation. Compounded path and drawdown ranges describe artificial paths of the same length, not uncertainty in the known historical realized path or future investment loss. For tail intervals require at least 400 dated observations (nominal 20 upper-tail observations at 5%); tail dependence can make effective support much smaller. Retain the descriptive point even if the range is withheld for thin tail support. Count valid draws exactly and withhold the entire metric interval if ANY draw is undefined or exceeds native log-domain bound, rather than silently selecting valid outcomes. Constant-return Sharpe or active information ratio is null, not zero.

No model, trial, parameter tuning, source acquisition, execution-cost validation or real prospective outcome is obtained here. To use these intervals as inferential confidence statements would require a preregistered estimand/decision margin, stationary/dependence assumptions, simulation or calibration suitable to the intended process, enough independent dates/tail events, selection/multiple-testing adjustment as appropriate and a genuine authorized out-of-sample cohort. All remain separate from the descriptive tool.

## Generated observed example (not market performance)

504 contiguous fictional labels 2025-01-01 through 2026-05-19, fixed PCG-generated common AR(1) coefficient .65 and active AR(1) coefficient .75 shocks, candidate and benchmark daily net-like fractions. Generator adds a positive stipulated active drift, but the realized finite sample has a **negative** annual arithmetic mean difference -3.0663 percentage points. Preserve it. The chosen example is not calibrated to any market. Observed candidate/benchmark compound returns -21.6190%/-18.1269%; max drawdown depths 41.2297%/41.6213%; signed one-session empirical ES 1.4572%/1.4171%. Nominal 5% tail mass 25.2 observations, not independent tail events.

Rounded illustrative ranges (percentage points for annual arithmetic mean and drawdown differences; bp of one-session loss for ES gap):

| Moving block length | Annual mean difference | Drawdown depth difference | One-session ES difference |
|---:|---:|---:|---:|
| 1 | -10.016 to +3.966 pp | -2.643 to +8.289 pp | -2.969 to +10.953 bp |
| 5 | -16.229 to +10.438 pp | -5.726 to +11.898 pp | -3.792 to +11.679 bp |
| 21 | -22.382 to +11.695 pp | -6.820 to +13.478 pp | -4.050 to +12.145 bp |
| 63 | -18.028 to +8.489 pp | -4.437 to +11.061 pp | -4.473 to +8.293 bp |

The 21-observation mean range is much wider than the dependence-ignoring length-one result; all contain zero. Width need not be monotonic in block length. There is no evidence of model superiority or equivalence. This is a negative generated point estimate and sensitivity of conditional scenario dispersion, not actual expected returns. Identical-armed series have exact zero paired difference ranges (where defined), even when individual ranges vary; shorter 168-observation witness withholds 63-block and thin-tail intervals and constant-return ratios.

Generated source pin `7a7b7dff25cfd8349fc633ed27884c1df0d3676c64237b60f04e56fd1290ce17`, plan pin `2181bb61643372cc06625b4583f819c29ca94e5207565a734f388b85cb2af8f7`, observed same-runtime canonical body `61d9890ebfccb0e5025f9ff307e8a9ac0556ca03b2c4d85a2465ad73cbb5f61a`. Floating arithmetic and RNG library/version identity can affect raw receipt bytes; do not demand cross-platform byte equality or interpret a matching digest as actual empirical credibility.

## Private invocation and verification

```text
python -I -B scripts/audit_paired_metric_intervals.py --source private-paired-returns.txt --plan private-cohort.json --expected-source-sha256 <pin> --expected-plan-sha256 <pin>
```

Default output omits dates, returns and metric ranges; only support counts and receipt commitment. Even those may be sensitive. Opt in to `--write-private-receipt` a new local file for full metrics and date support, never overwrite. `--verify-private-receipt` plus separately retained receipt SHA-256 recomputes exact bytes on a compatible runtime. No public upload of input or receipt. Unit tests use generated data only. Q180 remains partial: these are clearly labeled conditional intervals for the supported matched-return estimands, not complete validated uncertainty for every existing report, forecasting score, model, portfolio or regime.

Verification at B37 base `c6f8fe3a20cd96d1dffab10a27a312ac53299b90`: 14 focused cases (including redacted CLI, exact private receipt verification/tamper and no-overwrite), 75 total passing cases including existing paired return native validation, finance precision design and joint-dependence diagnostics. Ruff clean for the three changed Python files, one existing AnyIO pytest deprecation warning. No full hosted CI or empirical coverage claim.
