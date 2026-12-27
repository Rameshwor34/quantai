# B59 — Separate dated date, original issue and reopening settlement

Q042/Q044/Q045: actual issue invoice and coupon-schedule evidence for
original securities with a dated date before their first actual issue. B58
accepted the mathematical accrual but its audit identity validation required
an original issue on dated date and every reopening's original issue equal
to that date. Those conditions exclude real Treasury securities. B59 changes
that validation rather than silently relaxing the price reconciliation.

Evidence: five fixed-principal, semiannual, normal first-period securities
(three-year notes in February and March 2025, a February 10-year note, and
20/30-year bonds). Three cohorts also have two reopenings, giving 11 records.
The current public API returned these bounded results; publication date
labels in the independently retrieved PDF are not historical receipt times.

[Official Treasury dataset](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data),
[official 31 CFR 356 Appendix B, 2025 edition](https://www.govinfo.gov/content/pkg/CFR-2025-title31-vol2/pdf/CFR-2025-title31-vol2-part356-appB.pdf),
[public reuse terms](https://fiscaldata.treasury.gov/about-us/).
Regulatory calculation uses Appendix B II.D(2) for a new issue accruing
from the preceding coupon date, II.D(1) for a reopened issue, I.B for accrued
interest. The same B58 regular period model is retained.

Exact API request (UTC capture 2026-12-27 21:47:15.439386Z, 8231 bytes,
SHA-256 `9043cbccfb982008db460a361a9e80821e12867a154c3c2c24a31e50b566aba2`):
```text
https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=cusip%3Ain%3A%2891282CMM0%2C91282CMN8%2C91282CMS7%2C912810UG1%2C912810UJ5%29%2Cauction_date%3Agte%3A2025-02-01%2Cauction_date%3Alte%3A2025-04-30&fields=cusip%2Csecurity_type%2Csecurity_term%2Cauction_date%2Cissue_date%2Cdated_date%2Coriginal_issue_date%2Cmaturity_date%2Creopening%2Cint_rate%2Chigh_yield%2Cprice_per100%2Caccrued_int_per1000%2Cfirst_int_period%2Cfirst_int_payment_date%2Cint_payment_frequency%2Cfloating_rate%2Cinflation_index_security%2Ccallable%2Cpdf_filenm_comp_results&sort=auction_date&page%5Bsize%5D=30
```

Official result PDFs: [Feb 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250211_2.pdf),
[Feb 12](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250212_2.pdf),
[Feb 13](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250213_3.pdf),
[Feb 19](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250219_2.pdf),
[Mar 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250311_2.pdf),
[Mar 12](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250312_2.pdf),
[Mar 13](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250313_3.pdf),
[Mar 18](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250318_3.pdf),
[Apr 9](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250409_2.pdf),
[Apr 10](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250410_3.pdf),
[Apr 16](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250416_2.pdf).
Exact source bytes and SHA-256 pins in the audit script, raw bytes retained
only in the local capture for this run, not committed.

## Findings

- 11 API rows independently verified against 11 PDF documents, 121 document
  field comparisons. 22 clean price/accrued interest reconciliations, all match.
- Five original issues have nonzero accrued interest, including one auction
  **four calendar days after its dated date**, with original issue 13 days
  after dated date. An auction before dated date is not a universal rule.
- All six reopened issues have separately published original issue date
  distinct from dated date. Original issue identity is verified against the
  earlier original auction, not inferred from the coupon anchor.
- Actual normal first-period lengths 181 days (10 observations) and 184 days
  (one). Three-, ten-, twenty-, thirty-year original schedules have 6, 20,
  40, 60 cashflows respectively.
- Calculating elapsed accrual days from original issue, rather than dated date,
  understates the invoice by a nonzero amount for **all 11** records. Holding
  the published clean price and full-period denominator fixed, the controlled
  wrong-anchor accrued component excludes the preissue days. Rounded
  understatements range from $0.21060 to $1.70580 per $1,000; this is an
  invoice-component counterfactual, not a modeled change to clean price.

| Cohort | Dated to original issue (days) | Original issue to settlements (days) | Wrong-anchor omission per $1,000 |
|---|---:|---|---:|
| February 3-year | 3 | 0 | 0.35221 |
| February 10-year | 3 | 0, 27, 56 | 0.38328–0.38329 |
| February 30-year | 3 | 0, 27, 56 | 0.38328–0.38329 |
| February 20-year | 13 | 0, 31, 61 | 1.70580 |
| March 3-year | 2 | 0 | 0.21060 |

For 3 of the 11 rows, unrounded accrued instead of the regulatory rounded
invoice component alters the six-decimal clean display. The existing B58
Decimal direct-cashflow oracle, Fraction exact annuity, existing ACT/ACT
model and 44 hypothetical reinvestment scenario recurrence checks all
agree. Do not substitute actual issue date for dated date, do not assume
zero accrued on new issues, and do not treat an auction yield or clean price
as the account's realized return.

## Reproduce

```bash
python scripts/audit_treasury_delayed_issue.py --source-dir /authorized/local/capture
python scripts/audit_treasury_coupon_auctions.py --source-dir /authorized/local/prior-capture
python -m pytest -q tests/test_treasury_coupon.py tests/test_financial_fixed_income.py tests/test_treasury_bill_auction_review.py tests/test_economic_units.py
ruff check .
```

B58 actual source bytes refetched, both captures replayed; B58 exact previous stdout SHA-256
`465d84bface572e79881ff074b42b36f239b227a55d2d3128d6ab46badd28792`
unchanged. B59 stdout SHA-256
`f1a0914e1bcc966a4ff9f15627f24736efe326134110f4933e5d2400b498ad74`
repeated byte-identically. 75 combined tests pass (11 new), full repository
Ruff passes. Sources local only, no raw data uploaded.

Still scoped to normal, first regular period, nominal fixed-principal
noncallable securities. The study does not establish trading history,
actual execution, real reinvestment, SEC issuer credit, historical receipt
times, stubs, after-first-coupon reopenings, business-day or ex-coupon rules.
No historical campaign rerun; no future CPI observation accessed.
