# Customer-local neutral export integration: independent daily-return files

This concrete local task is for a researcher who already has separate
authorized strategy and benchmark daily return exports and wants a
second, reproducible descriptive arithmetic review without a paid
feed, new simulation, cloud account or file upload. The existing SDK
accepted a *paired* neutral input; the existing equity-curve intake
accepted paired NAV observations. This bridge solves a distinct data
preparation problem: two independently pinned neutral exports, explicit
units and dates, exact support agreement, then actual native validation.

## Verified product scope comparison

Official [QuantConnect local backtest results](https://www.quantconnect.com/docs/v2/local-platform/backtesting/results)
includes strategy equity, periodic returns, benchmark, fees and trade
exports. Its benchmark series may represent closing prices; do not
blindly treat those as simple daily returns. QuantAI's neutral bridge
does not run another backtest or claim native QuantConnect export
compatibility.

Official [Portfolio123 simulation assumptions](https://www.portfolio123.com/docs/research/simulation-assumptions/)
and [transaction cost model](https://www.portfolio123.com/docs/research/transaction-cost-model-a-k-a-slippage/)
describe simulation assumptions and different slippage options.
QuantAI's paired review is narrower: actual externally supplied return
observations with separately declared one-way turnover, benchmark left
unchanged under the native hypothetical fee model. It does not replicate
Portfolio123 slippage, fills, holdings or trading engine.

Official [MLflow classic model evaluation](https://mlflow.org/docs/latest/ml/evaluation/)
supports static datasets and precomputed predictions as well as model
metrics. QuantAI's narrow task concerns separately supplied financial
simple-return series, exact common date support and explicit return
basis/cost semantics. It does not compete on model training or experiment
tracking breadth.

These comparisons establish documented scope, not competitor feature
absence, superiority, uniqueness, provider pricing/free tiers, actual
buyer demand, market traction or customer savings. The local generated
example requires no connection to those services.

## Eight acceptance requirements

1. Provide a machine-readable, fixed neutral integration contract via
   describe. No vendor-specific automatic mapping or raw provider
   credentials. Explicit source authorization declarations (not
   independent rights proof) are checked before source reads. Generated
   controls are distinct from user-authorized local inputs.
2. Admit independently pinned local strategy and benchmark CSV files:
   restricted ASCII, consistent LF/CRLF, exact neutral headers,
   bounded 2–4,096 rows each, <=256 KiB each. Distinct file roles, no
   arbitrary columns, formulas, missing numbers or ambiguous units.
3. Require both explicit gross/net basis and matching declared currency
   codes, simple daily return convention and clock. The source compares
   declared codes, not currency entitlement or FX. No inferred
   calendar, external cash-flow adjustment, benchmark identity or
   annualization convention. Decimal fraction and percentage fields
   are converted exactly by text scaling, then native bounded binary64
   arithmetic is used; no silently coerced/rounded source values.
4. Validate strictly increasing unique dates and business weekdays if
   explicitly business_daily. Both date sets must be identical. A
   mismatched set produces a redacted blocked report and counts of
   unmatched observations, no native receipt or common-subset analysis.
   Do not sort, drop, fill, interpolate or select overlapping rows.
5. Enforce explicit one-way notional/start-NAV turnover fraction or
   percentage, or no turnover. No inference from trading volume or
   positions. Convert into the existing canonical paired source
   in local memory only. Gross basis and supplied turnover expose the
   native five hypothetical fee settings; net inputs or missing
   turnover explicitly withhold sensitivity. Benchmark unchanged under
   the hypothetical test.
6. Dispatch actual existing typed local SDK run_strategy and
   independently recompute via verify_strategy. Reconcile native
   observation count with admitted shared date support. All metrics and
   cost scenarios come from the native existing implementation; no
   alternative metric formula or performance/ranking claim. Nominal
   missing slots are not a verified exchange holiday calendar.
7. Create separate local integration summary and private native exact
   receipt plus private aggregate HTML. The latter gives strategy and
   benchmark total return, arithmetic annualized mean, annual volatility,
   zero-risk-free Sharpe, max drawdown, and native cost scenarios with
   tracking error. Returns/volatility/drawdown are fractional values,
   not percentages, and annual means are not CAGR. Private results may
   still be sensitive; no row-level dates, identities, or paired
   source rows are copied into HTML. The redacted JSON/HTML omit native
   financial values, dates, and all source pins. The separate private
   proof binds independent input and normalized paired digests and
   exact outputs.
8. Use a fresh local directory, exact source and declaration pins,
   deterministic generated test and independent same-runtime
   recomposition. Verify final output bytes/inventory; malformed input,
   tamper, pin failure, mismatched support and missing/invalid metrics
   remain explicit. No rights grant, external release, customer adoption,
   profitability, execution or independent authenticity inferred.

## Neutral export examples

For the strategy file with explicit turnover, generated values in
percentage units:

    date,daily_return,turnover
    2024-01-02,2,50
    2024-01-03,-1,100
    2024-01-05,0.5,25

Separately supplied benchmark in fractional units:

    date,daily_return
    2024-01-02,0.01
    2024-01-03,0
    2024-01-05,0.005

The declaration file (generated-only test, not actual customer data):

    {"schema":"quantai-separate-daily-return-contract-v1","mode":"generated_fixture","source_authorization":"generated_only_no_human","strategy_units":"percent","benchmark_units":"fraction","strategy_basis":"gross","benchmark_basis":"gross","strategy_currency":"USD","benchmark_currency":"USD","clock":"business_daily","return_convention":"daily_simple_return_no_external_cashflow_adjustment_declared","turnover_units":"one_way_percent"}

For future separately authorized local use, mode is authorized_local_inputs
and source_authorization is user_owned_or_authorized_declared; the user
must already be permitted to use both data exports and meet actual data
rights/consent handling. The tool does not verify the permission. If
turnover_units is not_provided the strategy header is date,daily_return.
Use one_way_fraction or one_way_percent only when the measured turnover
denominator is start NAV. Percent means 2 is 0.02, not 2.0. Exponent notation,
percentage signs, formatted thousands, headers/units guessed by name and
non-simple price/NAV data are outside this contract.

With the trusted existing project runtime, no new packages or network:

    python -I -S -B scripts/bridge_separate_returns.py describe

Pin the strategy, benchmark and declarations exact bytes independently.
Create a new local output directory:

    python -I -S -B scripts/bridge_separate_returns.py create --directory <fresh-output> --strategy <strategy.txt> --strategy-sha256 <pin> --benchmark <benchmark.txt> --benchmark-sha256 <pin> --declarations <declarations.json> --declarations-sha256 <pin>

Record returned private proof separately. Repeat using verify and
--expected-private-proof-sha256 <recorded-proof-pin>.

The generated example has three matching observations and one nominal
unobserved business-day slot. Hand-calculated compounded simple returns
are 0.014849 strategy and 0.01505 benchmark; the strategy *does not*
outperform the benchmark in this fixture. The native cost sensitivity
returns five hypothetical scenarios. A separate generated mismatch
moves one benchmark date: two shared, one strategy-only and one
benchmark-only observation; the bridge reports blocked and writes no
native result. This is not a market backtest or a customer trial.

No network, brokerage, model execution, external contact, payment,
customer data collection or raw source transfer by this workflow.
The original exact files and private proofs are retained only locally.

For an externally declared expected date ledger and a preparation-only workflow with separate user-controlled native job execution, use [separate return onboarding](separate_return_onboarding.md) instead. This direct bridge checks mutual date agreement only, supports explicit percent conversion, and immediately produces descriptive native review; it cannot prove expected calendar completeness. Both rely on the existing native strategy calculation, not a new model.
