# Treasury matched-maturity curve and bill conventions research (M1393–1400)

A local reproducibility-oriented U.S. Treasury macro input for a global research product. This is not a Nepal-centered project, a financial recommendation, market prediction, live feed, verified historical as-issued archive, arbitrage, tradeable bond portfolio, exact inflation expectation or a liquidity estimate. No raw rows are exported. Free retrieval does not determine rights for commercial redistribution; maintain conditional-review status.

## Reproduce privately

From the repository root using the project's existing Python environment:

```powershell
$source = "C:\path\to\private-pinned-source-folder"
python scripts/audit_treasury_curve_research.py --source-dir $source --receipt "C:\private-output\curve.json"
python scripts/audit_treasury_curve_research.py --source-dir $source --receipt "C:\private-output\curve.json" --verify-sha256 <printed-digest>
```

Four exact local required inputs: source_receipt.json, yield-curve-rates-1990-2024.csv, par-real-yield-curve-rates-2003-2024.csv, bill-rates-2002-2024.csv. Native Treasury parser verifies the established source receipt SHA and all exact files, schema and coverage. New private receipt only; no network or overwrite; verifier recomputes byte-for-byte from original sources and independent receipt pin. Native Treasury uses timezone data already available in the environment.

## Research protocol

Unlike the earlier Treasury feature-availability pilot, this fixed retrospective study assesses exact cross-curve maturity support, shape and quoting conventions. Three fixed method-boundary windows: 2003–Nov 2008, Dec 2008–5 Dec 2021, 6 Dec 2021–2024. Treasury real yield curve knot points changed on 1 Dec 2008 and nominal/real curve methodology switched from Hermite to monotone convex on 6 Dec 2021. Use exact same-date quotes, exact integer basis points (percentage point times 100), no cross-date nearest match, interpolation, missing-as-zero or historical availability inference. Nominal minus real is a matched-maturity **par-yield spread**, containing inflation compensation, risk/liquidity premia and methodology effects; it is not an exact zero-coupon breakeven or expected inflation estimate.

The maturity-specific 5-,7-,10-,20-,30-year matched cohorts are distinct from the common 5/7/10/20-year core and all-five full grid. Repeat the core metrics on the full-grid date intersection to isolate support changes. For every adjacent maturity and endpoint pair, exact integer decomposition nominal slope minus real slope equals spread slope. Classify nominal, real and spread curves as nonfalling with some rise, nonrising with some fall, flat or mixed. Report counts, negative/zero, rational mean and mean absolute bp rounded ties-to-even, discrete nearest-rank 5/50/95 percent quantiles (no interpolated quantiles). Suppress summary below 30 labels.

Separate adjacent change in 10-year spread requires both original source predecessors exactly match, within four calendar days; do not bridge missing values, dates or cross methodology changes. Calendar-year deletion range for mean spread if every omission preserves 30 labels and at least two original years, not a confidence interval or causal test. Methodological breakpoints and periods differ in duration and market context; comparing descriptive period results does not identify method effects.

Separate same-date bill convention common cohort: 13/26-week discount and coupon-equivalent quotations and 3/6-month nominal par-yield comparison as only an approximate maturity/instrument proxy. Discount basis is face/par and 360 days, coupon-equivalent purchase price and 365/366 days; differences do not measure liquidity, trade frictions or arbitrage. Compare three-state sign of 10-year-minus-short proxy (negative, zero, positive), rather than claim identical inversion signals. These are annual quoted yields, not holding-period returns, price changes or directly investable strategies.

## Actual private evidence (latest-capture historical descriptive only)

Two runs and independent original-source recomputation produced identical 64,420-byte aggregate receipt, SHA-256 8cb0632ab851f52120e09b99490a95c306b553b43fc7e63cab5dc7264bf788af, inner aggregate digest 6229a75f1c63fdc89adc08c774635d16a31a048ef5a42eaac019a3c0661cc658.

- Common nominal/real dates by fixed period: 1,480, 3,256, 768. The 5/7/10-year pair coverage is complete on these dates. 20-year complete counts 1,089, 3,256, 768 and 30-year counts 0, 2,951, 768. Core cohort 1,089, 3,256, 768; full cohort 0, 2,951, 768. First full-grid cell suppressed; no interpolation or substitution.
- Restricting the middle core to full-grid support shifts rounded 10-year par-yield spread mean from 194bp to 197bp (not an inflation forecast). First cohort has only core dates for full shape. Exact decomposition established for every included curve. One candidate adjacent change is rejected in the middle cohort by predecessor/gap control for both core and full support. Different method windows are never bridged.
- Same-date bill convention cohort counts 1,480, 3,253, 768. The 13-week coupon vs discount 10y-minus-short sign disagrees on 51, 28, 17 labels respectively; 26-week equivalents 132, 36, 25. This shows why a risk pipeline must record the rate quotation convention even when using a simple sign threshold.
- Core leave-one-year-out mean 10-year spread ranges (integer bp) 232–244, 190–197, 228–240; full-grid first period missing and middle 194–202. These ranges are not uncertainty intervals for inflation.

A reviewer can rerun exact pins, verify support and slope arithmetic, distinguish bill conventions, and avoid false liquid-market and inflation interpretations. Any operational use would require verified as-issued market feeds, executable prices and instrument day counts, rights, risk controls and a separately registered evaluation. No actual customer/revenue/valuation claims.
