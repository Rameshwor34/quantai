# B76 — issuer debt repricing scope (Q034, Q101, Q103)

**Evidence class:** retrospective issuer documentary facts plus conditional arithmetic. No market return,
equity-price sensitivity, live rates, actual future financing expense, investment recommendation or
account settlement. This extends the generated REIT analysis in B28 and the documented distributions in
B75; it does not establish historical investable REIT membership or alpha.

## Sources and chronology

Checked annual Item 7A against issuer PDFs and the corresponding EDGAR filings, including the following
filing-date and acceptance-display labels. The dates are observations of public documents, not authenticated
historical strategy receipt timestamps. Acceptance precedes the filing-date label in the 2025 report:
do not infer that every observer received the document on the acceptance date.

| Period end | Filing date | EDGAR acceptance display | Issuer PDF / filed report / filing index |
|---|---|---|---|
| 2022-12-31 | 2023-02-22 | 2023-02-22 16:07:07 | [Annual report Item 7A p.59](https://www.realtyincome.com/sites/realty-income/files/realty-income/quartly-and-annual/2023/annual-results/2022-annual-report.pdf), [10-K](https://www.sec.gov/Archives/edgar/data/726728/000072672823000044/o-20221231.htm), [index](https://www.sec.gov/Archives/edgar/data/726728/000072672823000044/0000726728-23-000044-index.html) |
| 2023-12-31 | 2024-02-21 | 2024-02-21 16:16:06 | [Annual report Item 7A pp.48–49](https://www.realtyincome.com/sites/realty-income/files/realty-income/quartly-and-annual/2024/2023-annual-report.pdf), [10-K](https://www.sec.gov/Archives/edgar/data/726728/000072672824000047/o-20231231.htm), [index](https://www.sec.gov/Archives/edgar/data/726728/000072672824000047/0000726728-24-000047-index.html) |
| 2024-12-31 | 2025-02-25 | 2025-02-25 16:09:40 | [10-K Item 7A pp.49–50](https://www.realtyincome.com/sites/realty-income/files/2025-02/O-%2012.31.24%2010K%20Document%20Final.pdf), [filed 10-K](https://www.sec.gov/Archives/edgar/data/726728/000072672825000055/o-20241231.htm), [index](https://www.sec.gov/Archives/edgar/data/726728/000072672825000055/0000726728-25-000055-index.htm) |
| 2025-12-31 | 2026-02-25 | 2026-02-24 17:44:51 | [10-K Item 7A pp.52–53](https://www.realtyincome.com/sites/realty-income/files/2026-02/q4-realty-income-12-31-25-10k.pdf), [filed 10-K](https://www.sec.gov/Archives/edgar/data/726728/000072672826000011/o-20251231.htm), [index](https://www.sec.gov/Archives/edgar/data/726728/000072672826000011/0000726728-26-000011-index.htm) |

Source facts are isolated amounts, not full source tables; the issuer PDF and EDGAR version are republications,
not independent market feeds. The first three years' fixed/variable principal and fair-value aggregates
(12 displayed amounts) agree across formats. The 2025 fixed subtotal, fixed estimated fair subtotal and three
variable principal categories (five displayed amounts) agree too. Variable totals for 2025 were calculated
from the categories, not treated as separately displayed totals in Item 7A. Consolidated principal excludes
accounting adjustments, such as financing-cost balances, premiums and discounts as specified in each report.
The estimated fair values are different measures, not principal, transaction prices or realized gains.

## Actual scope, conditional expense changes

All amounts USD million. The analytical formula is a constant-exposure one-year conditional change
`reported effective variable principal × shock_bp / 10000`, with no future refinancing, term reset, hedging
change, FX change or reduction in principal assumed. This is not a projected income statement.
The reported narrative sensitivity is separately reconciled using the principal appropriate to its stated scope.
Exact rational calculations preserve precision; round only for comparison with a one-decimal disclosure.

| Year | Derived all-variable +100bp | Calculation in narrative scope +100bp | Issuer displayed | Incorrect full-principal +100bp |
|---|---:|---:|---:|---:|
| 2022 | 27.290 | 20.272 (revolving facility only) | 20.3 | 179.355 |
| 2023 | 12.644 | 12.644 (all effective variable) | 12.6 | 214.809 |
| 2024 | 11.302 | 11.302 (all effective variable) | 11.3 | 265.108 |
| 2025 | 20.234 | 20.234 (all effective variable) | 20.2 | 291.161 |

The 2022 narrative specifically refers to revolving credit, not all table variable exposure. The separate
commercial paper amount of 701.8 explains the difference of 7.018 million under the simple conditional
100bp calculation. Do not label the first row a source error or compare its narrative figure directly to
the 2023 all-variable narrative. The 2023 maturity footnote identifies a 500.0 million fixed-to-floating
swap exposure on otherwise fixed-rate notes; an interest label on an instrument is not a sufficient
classification of effective exposure. Conversely, term-loan fixed-rate swaps support treating those
reported effective amounts as fixed, not adding the contractual floating loan a second time.
The 2025 Item 7A table explicitly classifies swapped term loans as effective fixed exposure. The 2025 fixed
principal comprises 1,711.0 term loans, 37.9 mortgages and 25,343.8 notes; these sum to 27,092.7.

2024→2025 effective variable exposure changes by +893.2 million; the conditional all-variable 100bp
expense sensitivity rises by 8.932 million. This cannot identify the causal effect of interest rates,
actual financing expense or equity performance because the issuer's portfolio, debt and hedge positions
change. Estimated fixed fair value versus principal was −1,346.5 million in 2024 and −696.6 million in
2025, not financial profit, mark change under the stipulated shock or instrument-level DV01.

## Implementation and verification

- `src/quantai/research/reit_debt_snapshot_review.py`: explicit issuer, reporting unit, hedge-effective
  principal basis, dated EDGAR labels and distinct narrative scope; exact signed shock calculations,
  independently reported rounding residuals, and no conversion of fair value to repricing principal. Rejects
  incompatible date chronology, unsupported unit/basis, nonfinite or non-exact source points, scope exceeding
  variable principal, and comparability errors. A differently scoped narrative change is withheld.
  Source disagreements are retained, not silently corrected; missing actual historical receipt always remains null.
- `scripts/audit_realty_income_debt_snapshot.py`: four years × nine shocks (±25, ±50, ±100, ±200, 0bp);
  216 independently recomputed Decimal comparisons plus five separately displayed component reconciliations.
  Exact repeated receipt SHA-256 `9d975a1c29cc65deeec578308ac9cb0cb3e4c0b8599d69b29294292fc65ebe61`.
- 49 new tests and 67 existing distribution/classification/basis tests: **116 passed**, zero failures, skips
  or errors (JUnit `01fac2dcf4cf31cce73aba95188e095e5e973f456958ab0efb0e4156be32b704`).
  Full Ruff clean. Initial test launch with three wrong paths produced no tests; reran the actual five paths.
  Entire repo regression is not claimed in this fresh environment. Prior B73 integrated 869-test scope
  remains unchanged as historical evidence, and full hosted CI is separately verified after push.

Q034 now includes actual issuer debt terms and year-end repricing disclosures for one equity REIT, but remains
partial: independent daily marks, matched income-inclusive benchmarks, real member classifications, timing,
a valid real-estate sector association test, full borrowing/reset/hedging terms and source rights remain.
Q101 same-issuer republication arithmetic is not independently verified market truth. Q103 EDGAR labels
and the reporting period are separate; source publication/ingestion/revision timestamps and historical receipt
are not known. No state is promoted and no original frozen campaign is changed.
